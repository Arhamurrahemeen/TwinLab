"""
serial_bridge.py — USB serial -> MQTT for the exhibition rig (firmware/twinlab_rig_v1, RIG_WIFI 0).

The rig prints one line per ~1.3 s window:
    [TL-B49244] RPM 600 | Vib RMS 0.012 g | Peak 0.035 g | Temp 27.40 C | RH 55.2 %
This parses it and publishes each value on the locked contract (CLAUDE.md §4):
    twinlab/device/{device_id}/sensor/{sensor}   {"value", "unit", "ts"}
ts is the laptop clock (the board has no RTC and no network in USB mode).

Usage:  .venv\\Scripts\\python serial_bridge.py [COM3]
"""
import json
import re
import sys
import time

import paho.mqtt.client as mqtt
import serial

PORT      = sys.argv[1] if len(sys.argv) > 1 else "COM3"
BAUD      = 115200
MQTT_HOST = "localhost"
MQTT_PORT = 1883

LINE_RE = re.compile(r"\[(?P<id>[\w\-]+)\] RPM (?P<rpm>[\d.]+)")
FIELDS = [   # (regex, sensor, unit)
    (re.compile(r"Vib RMS (?P<v>[\d.]+) g"), "vibration", "g"),
    # Phase 26 window features (rig firmware vibfeat.h). "nan" (no rpm yet / above Nyquist) never matches, so it is skipped.
    (re.compile(r"Peak (?P<v>[\d.]+) g"), "vib_peak", "g"),
    (re.compile(r"Crest (?P<v>[\d.]+)"), "vib_crest", ""),
    (re.compile(r"Kurt (?P<v>[\d.]+)"), "vib_kurtosis", ""),
    (re.compile(r"\b1x (?P<v>[\d.]+)"), "vib_1x", "g"),
    (re.compile(r"\b2x (?P<v>[\d.]+)"), "vib_2x", "g"),
    (re.compile(r"\b3x (?P<v>[\d.]+)"), "vib_3x", "g"),
    (re.compile(r"Res (?P<v>[\d.]+)"), "vib_resid", ""),
    (re.compile(r"Temp (?P<v>-?[\d.]+) C"), "temperature", "C"),
    (re.compile(r"RH (?P<v>[\d.]+) %"), "humidity", "%"),
]


def parse(line):
    """One rig line -> (device_id, [(sensor, value, unit), ...]) or None."""
    m = LINE_RE.search(line)
    if not m:
        return None
    readings = [("rpm", float(m["rpm"]), "rpm")]
    for rx, sensor, unit in FIELDS:
        f = rx.search(line)
        if f:   # a missing field (e.g. "MPU6050 not reading") is skipped, not zeroed
            readings.append((sensor, float(f["v"]), unit))
    return m["id"], readings


def selftest():
    dev, r = parse("[TL-B49244] RPM 600 | Vib RMS 0.012 g | Peak 0.035 g | Temp 27.40 C | RH 55.2 %")
    assert dev == "TL-B49244" and r == [("rpm", 600.0, "rpm"), ("vibration", 0.012, "g"),
                                        ("vib_peak", 0.035, "g"), ("temperature", 27.4, "C"), ("humidity", 55.2, "%")], r
    dev, r = parse("[TL-B49244] RPM 0 | Vib: MPU6050 not reading (check 0x68 wiring) | Temp 28.4 C | RH 34.0 %")
    assert [s for s, _, _ in r] == ["rpm", "temperature", "humidity"], r
    assert parse("I (811) wifi_init: something") is None
    # Phase 26 extended line: features published; nan harmonics skipped
    dev, r = parse("[TL-B49244] RPM 1800 | Vib RMS 0.040 g | Peak 0.130 g | Crest 3.25 | Kurt 3.10 | 1x 0.0500 | 2x 0.0100 | 3x nan | Res 0.190 | Temp 27.40 C | RH 55.2 %")
    d = {s: v for s, v, _ in r}
    assert d["vib_peak"] == 0.13 and d["vib_crest"] == 3.25 and d["vib_1x"] == 0.05 and d["vib_resid"] == 0.19
    assert "vib_3x" not in d and d["vibration"] == 0.04 and d["temperature"] == 27.4


def main():
    selftest()
    client = mqtt.Client()
    client.connect(MQTT_HOST, MQTT_PORT, keepalive=60)
    client.loop_start()
    print(f"[MQTT] connected to {MQTT_HOST}:{MQTT_PORT}")

    while True:   # survive USB unplug/replug during the demo
        try:
            ser = serial.Serial(baudrate=BAUD, timeout=2)
            ser.port, ser.dtr, ser.rts = PORT, False, False   # released lines: don't hold the ESP32 in reset/bootloader
            ser.open()
            with ser:
                print(f"[SERIAL] reading {PORT}")
                while True:
                    line = ser.readline().decode("utf-8", "replace").strip()
                    parsed = parse(line)
                    if not parsed:
                        continue
                    dev, readings = parsed
                    ts = int(time.time() * 1000)
                    for sensor, value, unit in readings:
                        client.publish(f"twinlab/device/{dev}/sensor/{sensor}",
                                       json.dumps({"value": value, "unit": unit, "ts": ts}))
                    print(f"[OK] {dev} " + " ".join(f"{s}={v}" for s, v, _ in readings))
        except serial.SerialException as e:
            print(f"[ERROR] {PORT}: {e} — retrying in 2 s")
            time.sleep(2)


if __name__ == "__main__":
    main()
