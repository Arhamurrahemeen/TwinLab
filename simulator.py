"""
TwinLab sensor simulator — registry-driven + sim_control aware.
Reads active simulator devices from MongoDB and publishes their sensors.
Each tick checks the sim_control doc to apply base values, generator state, and injectors.
"""

import json
import math
import random
import time

import paho.mqtt.client as mqtt
import pymongo

MQTT_HOST  = "localhost"
MQTT_PORT  = 1883
MONGO_URI  = "mongodb://admin:twinlab123@localhost:27017"
MONGO_DB   = "twinlab"
REFRESH_S  = 30   # seconds between device-list reloads from Mongo

# Fuel-theft injection drain rate per tick (1 s) — drops 5 L in ~5 s to trigger alert fast
THEFT_DRAIN_PER_TICK  = 1.0
NORMAL_DRAIN_PER_TICK = 0.01   # slow burn when generator is on

# In-memory fuel level per device (stateful — drains over time)
_fuel_level:    dict = {}   # {device_id: float}
_doc_base_fuel: dict = {}   # {device_id: float}  last seen base_values.fuel_level


def _injector_active(ctrl: dict, name: str) -> bool:
    now_ms = int(time.time() * 1000)
    inj    = ctrl.get("inject", {}).get(name, {})
    return bool(inj.get("active")) and int(inj.get("until_ts", 0)) > now_ms


# ── Phase 26: feature-level vibration (FYDP twin + engine) ───────────────────────────────────────
# Sensor name -> unit for the window features a feature-enabled simulated machine publishes.
# Same names as backend/engine/features.py FEATURE_SENSORS ("vibration" is the RMS).
FEATURE_SENSOR_UNITS = {
    "vibration": "g", "vib_peak": "g", "vib_crest": "", "vib_kurtosis": "",
    "vib_1x": "g", "vib_2x": "g", "vib_3x": "g", "vib_resid": "",
}
_FEATURE_KEYS = {"vibration": "rms", "vib_peak": "peak", "vib_crest": "crest", "vib_kurtosis": "kurtosis",
                 "vib_1x": "a1x", "vib_2x": "a2x", "vib_3x": "a3x", "vib_resid": "resid_frac"}
REF_LOAD_A  = 18.0    # load at which the base "vibration" slider value is the healthy RMS
LOAD_EXP    = 1.2     # healthy RMS ~ load^1.2 (the twin learns this from healthy data)
FAULT_NAMES = ("imbalance", "looseness", "bearing_wear")


def ramp(ctrl: dict, name: str, now_ms: int) -> float:
    """0..1 severity of a ramped fault injector: 0 if inactive/expired, rises linearly over ramp_s from since_ts."""
    inj = ctrl.get("inject", {}).get(name, {})
    if not inj.get("active") or int(inj.get("until_ts", 0)) <= now_ms:
        return 0.0
    since = inj.get("since_ts")
    if since is None:
        return 1.0
    ramp_s = max(float(inj.get("ramp_s", 60)), 1.0)
    return max(0.0, min(1.0, (now_ms - int(since)) / (ramp_s * 1000.0)))


def feature_values(load: float, ctrl: dict, now_ms: int) -> dict:
    """One window of simulated vibration features {rms, peak, crest, kurtosis, a1x, a2x, a3x, resid_frac}.
    SIMULATED: validates the pipeline, says nothing about accuracy on a real machine."""
    base_vib = ctrl.get("base_values", {}).get("vibration", 0.05)
    imb, loose, wear = (ramp(ctrl, n, now_ms) for n in FAULT_NAMES)

    rms   = base_vib * (max(load, 0.1) / REF_LOAD_A) ** LOAD_EXP * math.exp(random.gauss(0, 0.03))
    a1x   = 1.25 * rms * (1 + random.gauss(0, 0.03))
    a2x   = 0.25 * rms * (1 + random.gauss(0, 0.05))
    a3x   = 0.10 * rms * (1 + random.gauss(0, 0.05))
    crest = 3.3 + random.gauss(0, 0.1)
    kurt  = 3.0 + random.gauss(0, 0.1)
    resid = 0.19 + random.gauss(0, 0.01)

    if imb:      # added mass: 1x and overall level rise
        rms *= 1 + 2.0 * imb
        a1x *= 1 + 3.0 * imb
    if loose:    # looseness: harmonics + impacting
        rms *= 1 + 0.8 * loose
        a2x *= 1 + 6.0 * loose
        a3x *= 1 + 8.0 * loose
        kurt += 2.5 * loose
        resid += 0.10 * loose
    if wear:     # bearing wear: impulsive broadband energy
        rms *= 1 + 0.4 * wear
        kurt += 5.0 * wear
        crest += 2.0 * wear
        resid += 0.35 * wear
    return {"rms": rms, "peak": rms * crest, "crest": crest, "kurtosis": kurt,
            "a1x": a1x, "a2x": a2x, "a3x": a3x, "resid_frac": min(resid, 0.95)}


def _sensor_value(sensor: str, t: int) -> tuple:
    """Fallback for sensors not driven by sim_control (accel, gyro, etc.)."""
    if sensor == "accel_x":
        return round(random.uniform(-0.05, 0.05), 4), "g"
    if sensor == "accel_y":
        return round(random.uniform(-0.05, 0.05), 4), "g"
    if sensor == "accel_z":
        return round(1.0 + random.uniform(-0.02, 0.02), 4), "g"
    if sensor == "gyro_x":
        return round(random.uniform(-0.5, 0.5), 3), "deg/s"
    if sensor == "gyro_y":
        return round(random.uniform(-0.5, 0.5), 3), "deg/s"
    if sensor == "gyro_z":
        return round(random.uniform(-0.5, 0.5), 3), "deg/s"
    return round(50.0 + 10 * math.sin(t * 0.1) + random.uniform(-1, 1), 2), ""


def _get_sim_ctrl(sim_col, device_id: str) -> dict:
    """Fetch sim_control doc for a device, return defaults if missing."""
    try:
        return sim_col.find_one({"device_id": device_id}, {"_id": 0}) or {}
    except Exception as e:
        print(f"[ERROR] sim_control fetch failed ({device_id}): {e}")
        return {}


def _compute_values(device_id: str, sensors: list, ctrl: dict, t: int) -> dict | None:
    """
    Compute {sensor: (value, unit)} for all sensors using the sim_control doc.
    Returns None if the device should not publish this tick: offline-injection,
    or generator_on is False (unless a fuel-theft injection is in progress,
    which needs fuel_level readings to keep flowing so the theft rule can fire).
    """
    gen_on   = ctrl.get("generator_on", True)
    base     = ctrl.get("base_values", {})
    theft    = _injector_active(ctrl, "fuel_theft")
    overheat = _injector_active(ctrl, "overheat")
    overload = _injector_active(ctrl, "overload")
    offline  = _injector_active(ctrl, "offline")

    if offline:
        return None
    if not gen_on and not theft:
        return None

    # Operating load for this tick, shared by load_current and the vibration features so they stay consistent.
    if not gen_on or theft:
        load = random.uniform(0.0, 0.5)
    elif overload:
        load = 55.0 + random.uniform(0, 5)
    else:
        load = base.get("load_current", 18.0) + random.uniform(-2, 2)
    now_ms = int(time.time() * 1000)
    feat = feature_values(load, ctrl, now_ms) if "vib_1x" in sensors else None   # feature-enabled machines only

    values = {}
    for sensor in sensors:

        if sensor == "fuel_level":
            doc_fuel = base.get("fuel_level", 70.0)

            # Reset tracked level when the operator moves the slider to a new value
            if device_id not in _fuel_level:
                _fuel_level[device_id]    = doc_fuel
                _doc_base_fuel[device_id] = doc_fuel
            elif _doc_base_fuel.get(device_id) != doc_fuel:
                if not theft:   # don't interrupt an active theft scenario
                    _fuel_level[device_id] = doc_fuel
                _doc_base_fuel[device_id] = doc_fuel

            if theft:
                _fuel_level[device_id] = max(0.0, _fuel_level[device_id] - THEFT_DRAIN_PER_TICK)
            elif gen_on:
                _fuel_level[device_id] = max(0.0, _fuel_level[device_id] - NORMAL_DRAIN_PER_TICK)
            # generator off → level stays flat

            values[sensor] = (round(_fuel_level[device_id], 2), "L")

        elif sensor == "load_current":
            values[sensor] = (round(load, 2), "A")

        elif sensor == "temperature":
            if overheat:
                val = round(95.0 + random.uniform(0, 5), 2)
            else:
                base_temp = base.get("temperature", 35.0)
                val = round(base_temp + random.uniform(-1, 1), 2)
            values[sensor] = (val, "C")

        elif sensor == "humidity":
            base_hum = base.get("humidity", 55.0)
            values[sensor] = (round(base_hum + random.uniform(-2, 2), 2), "%")

        elif feat is not None and sensor in FEATURE_SENSOR_UNITS:
            values[sensor] = (round(feat[_FEATURE_KEYS[sensor]], 5), FEATURE_SENSOR_UNITS[sensor])

        elif sensor == "vibration":
            # Same scale as the firmware: EMA of |accel| - 1g, in g (~0.0 idle, alert > 0.15)
            base_vib = base.get("vibration", 0.05)
            if overload:
                base_vib = max(base_vib, 0.4)
            values[sensor] = (round(max(0.0, base_vib + random.uniform(-0.01, 0.01)), 3), "g")

        else:
            values[sensor] = _sensor_value(sensor, t)

    return values


def _load_devices(col):
    """Return list of {device_id, sensors} for active simulator devices."""
    try:
        return list(col.find(
            {"source": "simulator", "status": "active"},
            {"_id": 0, "device_id": 1, "sensors": 1},
        ))
    except Exception as e:
        print(f"[ERROR] Mongo query failed: {e}")
        return []


def _log_devices(devices):
    if not devices:
        print("[SIM] No active simulator devices in registry. Waiting...")
        return
    for d in devices:
        print(f"[SIM] Tracking '{d['device_id']}' -> sensors: {d.get('sensors', [])}")


def main():
    mqtt_client = mqtt.Client()
    mqtt_client.reconnect_delay_set(min_delay=1, max_delay=30)
    while True:   # broker not up yet: retry instead of crashing
        try:
            mqtt_client.connect(MQTT_HOST, MQTT_PORT)
            break
        except OSError as e:
            print(f"[MQTT] Broker unreachable ({e}), retrying in 3s")
            time.sleep(3)
    mqtt_client.loop_start()

    mongo   = pymongo.MongoClient(MONGO_URI, serverSelectionTimeoutMS=3000)
    col     = mongo[MONGO_DB]["devices"]
    sim_col = mongo[MONGO_DB]["sim_control"]

    print("[TwinLab Simulator] Starting — registry-driven + sim_control mode")
    devices      = _load_devices(col)
    last_refresh = time.time()
    _log_devices(devices)

    t = 0
    while True:
        # Reload device list on schedule
        if time.time() - last_refresh >= REFRESH_S:
            fresh = _load_devices(col)
            if fresh != devices:
                devices = fresh
                print(f"[SIM] Registry refreshed — {len(devices)} active simulator device(s)")
                _log_devices(devices)
            last_refresh = time.time()

        # Publish one reading per sensor per device
        for device in devices:
            device_id = device["device_id"]
            ctrl      = _get_sim_ctrl(sim_col, device_id)
            values    = _compute_values(device_id, device.get("sensors", []), ctrl, t)

            if values is None:
                print(f"[SIM-CTRL] {device_id} not publishing (offline or generator off) — skipping")
                continue

            for sensor, (value, unit) in values.items():
                topic   = f"twinlab/device/{device_id}/sensor/{sensor}"
                payload = json.dumps({"value": value, "unit": unit, "ts": int(time.time() * 1000)})
                mqtt_client.publish(topic, payload)
                print(f"[SIM] {topic} -> {value} {unit}")

        t += 1
        time.sleep(1)


if __name__ == "__main__":
    main()
