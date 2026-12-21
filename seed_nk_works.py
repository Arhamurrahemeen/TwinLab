"""
TwinLab demo-plant seed script — idempotent, upsert-based (Phase 28).
Registers the fictional "NK Demo Plant (Simulated)": 8 SIMULATED machines with a floor layout, so the plant
screen (#/plant) is full for the FYDP defence. It is a demo plant, not a customer: every machine is source=simulator.
Safe to re-run: upserts by device_id; run_hours is only $setOnInsert. Re-running resets each machine's sim_control.
"""

import os
from datetime import datetime, timezone

import pymongo
from dotenv import load_dotenv

load_dotenv("backend/.env")
MONGO_URI = "mongodb://admin:twinlab123@localhost:27017"
MONGO_DB  = "twinlab"

PLANT = "NK Demo Plant (Simulated)"

# Same simulated vibration feature set NFL-SITE-COMP-02 uses (Phase 26): "vibration" is the RMS the threshold and twin read.
VIB_SENSORS = ["accel_x", "accel_y", "accel_z", "vibration", "vib_peak", "vib_crest", "vib_kurtosis",
               "vib_1x", "vib_2x", "vib_3x", "vib_resid"]

# Vibration max 0.10 g against a 0.04 g healthy baseline: an imbalance fault (about 3x) breaches it, bearing wear
# (about 1.4x) does not, so the demo shows the twin catching wear that the threshold never would.
# Temperature bases sit mid-band: simulator noise is +/-1 C, a base on a limit flaps OK<->CHECK.
# load_current base 18 A = the simulator's reference load, so base vibration is the healthy RMS.
#        id        name           type          x     z    temp  tmax  load_max
MACHINES = [
    ("NK-M-01",  "Motor 1",       "motor",      -5.7, -3.5, 45,   70,   28),
    ("NK-M-02",  "Motor 2",       "motor",      -1.9, -3.5, 47,   70,   28),
    ("NK-P-01",  "Coolant Pump 1", "pump",       1.9, -3.5, 40,   65,   28),
    ("NK-G-01",  "Standby Genset", "genset",     5.7, -3.5, 35,   55,   30),
    ("NK-C-01",  "Air Compressor", "compressor", -5.7, 2.3, 55,   80,   28),
    ("NK-CH-01", "Process Chiller", "chiller",  -1.9, 2.3, 20,   35,   28),
    ("NK-M-03",  "Motor 3",       "motor",       1.9,  2.3, 45,   70,   28),
    ("NK-P-02",  "Coolant Pump 2", "pump",       5.7,  2.3, 40,   65,   28),
]


def _device(dev_id, name, asset_type, x, z, temp, tmax, load_max):
    sensors = ["temperature", "load_current"] + VIB_SENSORS + (["fuel_level"] if asset_type == "genset" else [])
    thresholds = {
        "temperature":  {"min": None, "max": tmax},
        "load_current": {"min": None, "max": load_max},
        "vibration":    {"min": None, "max": 0.10},
    }
    base = {"temperature": temp, "load_current": 18, "vibration": 0.04}
    if asset_type == "genset":
        thresholds["fuel_level"] = {"min": 20, "max": None}
        base["fuel_level"] = 70
    dev = {
        "device_id": dev_id,
        "name": f"NK Demo Plant - {name}",
        "location": PLANT,
        "plant": PLANT,
        "sensors": sensors,
        "description": "Demo plant machine (simulated).",
        "source": "simulator",
        "thresholds": thresholds,
        "status": "active",
        "asset_type": asset_type,
        "criticality": "medium",
        "vendor_name": "Demo Vendor",
        "run_hours_threshold": 500,
        "contacts": [{"role": "owner", "name": "Demo Owner", "whatsapp": ""}],
        "layout": {"x": x, "z": z, "rot": 0},
    }
    return dev, base


def _default_ctrl(device_id: str, base_values: dict) -> dict:
    names = ("fuel_theft", "overheat", "overload", "offline", "imbalance", "looseness", "bearing_wear")
    return {
        "device_id":    device_id,
        "generator_on": True,
        "base_values":  base_values,
        "inject":       {n: {"active": False, "until_ts": 0} for n in names},
        "updated_at":   datetime.now(timezone.utc).isoformat(),
    }


def main():
    db  = pymongo.MongoClient(MONGO_URI)[MONGO_DB]
    now = datetime.now(timezone.utc)

    for row in MACHINES:
        dev, base = _device(*row)
        db.devices.update_one(
            {"device_id": dev["device_id"]},
            {"$set": {**dev, "updated_at": now}, "$setOnInsert": {"created_at": now, "run_hours": 0.0}},
            upsert=True,
        )
        db.sim_control.update_one(
            {"device_id": dev["device_id"]},
            {"$set": _default_ctrl(dev["device_id"], base)},
            upsert=True,
        )
        print(f"[SEED] upserted {dev['device_id']}")

    print("[OK]")


if __name__ == "__main__":
    main()
