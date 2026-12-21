"""
FYDP twin + engine endpoints (Phase 26). Separate from the threshold verdict in health.py / alerts.py:
nothing here creates an alert or a push.

GET  /devices/{id}/engine                 health index, P-point, time-to-F
GET  /devices/{id}/twin                   expected vs measured, residuals, short history
POST /devices/{id}/engine/train?minutes=  fit the twin + forest on the last N minutes (run on a HEALTHY period)
"""

import logging
import math
import re
import threading
import time
from collections import deque

import numpy as np
from fastapi import APIRouter, HTTPException, Query

import health
from config import settings
from db.influx import get_query_api, run_blocking
from db.mongo import get_db
from engine import store
from engine.engine_health import Tracker
from engine.features import FEATURE_SENSORS
from engine.pipeline import EngineModel
from engine.twin import NotEnoughData

log = logging.getLogger("twinlab.engine")
router = APIRouter()

_SAFE_ID = re.compile(r"^[\w\-]+$")
HISTORY_LEN = 120
TRAIN_BUCKET_S = 2
FIXED_TOLERANCE = 0.05   # relative drift a fixed-speed machine may show (warm-up) and still read healthy
FIXED = "fixed"        # machine with no speed/load sensor: features-only engine + a baseline instead of a speed twin


def operating_point(sensors: list, override: str | None = None) -> str | None:
    """Which sensor is the operating point: rpm, else load current, else FIXED (a machine run at one speed).
    `override` (the device's engine_u) forces FIXED, or picks rpm / load_current when that sensor is published, e.g. a rig
    that shows an rpm reading on the dashboard whose tach is not trustworthy enough to model against."""
    if override == FIXED and "vibration" in sensors: return FIXED
    if override in ("rpm", "load_current") and override in sensors: return override
    if "rpm" in sensors: return "rpm"
    if "load_current" in sensors: return "load_current"
    return FIXED if "vibration" in sensors else None

_models: dict = {}     # {device_id: EngineModel | None}   None = looked, nothing saved
_trackers: dict = {}   # {device_id: Tracker}
_cache: dict = {}      # {device_id: {"rx": last_rx_ms, "result": dict}}  recompute only on a new window
_history: dict = {}    # {device_id: deque[{ts, exp_rms, rms, exp_temp, temp}]}
_lock = threading.Lock()   # /engine and /twin are polled together from worker threads: one window must advance the tracker once


def _validate(device_id: str) -> str:
    if not _SAFE_ID.match(device_id):
        raise HTTPException(400, "Invalid device_id format")
    return device_id


def _val(readings: dict, sensor: str):
    r = readings.get(sensor)
    return None if r is None else r.get("value")


def row_from_last_known(readings: dict, u_name: str) -> dict:
    """One scoring row from the latest value of every sensor. Missing sensors are simply absent."""
    row = {feat: _val(readings, sensor) for sensor, feat in FEATURE_SENSORS.items()}
    row["u"] = 1.0 if u_name == FIXED else _val(readings, u_name)
    row["temp"] = _val(readings, "temperature")
    return row


def _get_model(device_id: str):
    if device_id not in _models:
        try:
            _models[device_id] = store.load(device_id)
        except Exception as e:     # corrupt file must not take the endpoint down
            log.error(f"[engine] could not load model for {device_id}: {e}")
            _models[device_id] = None
    return _models[device_id]


async def _device(device_id: str) -> dict:
    device = await get_db().devices.find_one({"device_id": device_id}, {"_id": 0})
    if not device:
        raise HTTPException(404, f"Device '{device_id}' not found")
    return device


def _source_label(device: dict) -> str:
    return "real" if device.get("source") == "hardware" else "simulated"


def _assess(device_id: str, model: EngineModel, readings: dict, last_rx: int) -> dict:
    """Blocking part: score the latest window and advance the tracker. Cached per window."""
    with _lock:                                  # scoring is milliseconds; one lock for all devices is plenty
        return _assess_locked(device_id, model, readings, last_rx)


def _assess_locked(device_id: str, model: EngineModel, readings: dict, last_rx: int) -> dict:
    hit = _cache.get(device_id)
    if hit and hit["rx"] == last_rx:
        return hit["result"]
    row = row_from_last_known(readings, model.meta["u_name"])
    a = model.assess(row)
    b = model.meta.get("baseline")
    if a["state"] == "ok" and b:                  # fixed-speed machine: the "twin" is the healthy baseline
        a["expected"] = {"rms": b["rms"], "temp": None}
        a["z_rms"] = (row["rms"] - b["rms"]) / b["sd"]
    if a["state"] != "ok":
        result = {"state": a["state"]}
    else:
        tr = _trackers.setdefault(device_id, Tracker(p_thresh=model.meta["p_thresh"], k=model.meta["k"],
                                                     n=model.meta["n"], f_level=model.meta["f_level"]))
        t = tr.update(last_rx / 1000.0, a["hi_raw"])
        result = {"state": "ok", "hi": t["hi"], "hi_raw": a["hi_raw"], "p_point": t["p_point"],
                  "p_since": t["p_since"], "ttf_h": t["ttf_h"], "ttf_reason": t["ttf_reason"],
                  "features": a["features"], "z_rms": a["z_rms"], "z_temp": a["z_temp"], "expected": a["expected"],
                  "measured": {"rms": row["rms"], "temp": row["temp"]}, "u": row["u"]}
        _history.setdefault(device_id, deque(maxlen=HISTORY_LEN)).append({
            "ts": last_rx, "exp_rms": a["expected"]["rms"], "rms": row["rms"],
            "exp_temp": a["expected"]["temp"], "temp": row["temp"]})
    _cache[device_id] = {"rx": last_rx, "result": result}
    return result


async def _state(device_id: str) -> tuple[dict, dict]:
    """(base response, scored result). Handles every non-scoring state without computing."""
    _validate(device_id)
    device = await _device(device_id)
    readings = dict(health.last_known.get(device_id, {}))
    now_ms = int(time.time() * 1000)
    last_rx = max((r.get("rx") or r.get("ts") or 0 for r in readings.values()), default=0)
    base = {"device_id": device_id, "source": _source_label(device)}
    if not readings or (now_ms - last_rx) > health.STALE_S * 1000:
        return {**base, "state": "no_signal"}, {}
    model = _get_model(device_id)
    if model is None:
        return {**base, "state": "untrained"}, {}
    result = await run_blocking(_assess, device_id, model, readings, last_rx)
    return {**base, "meta": model.meta}, result


@router.get("/{device_id}/engine")
async def engine_state(device_id: str):
    base, r = await _state(device_id)
    if "state" in base:
        return base
    return {**base, **{k: r[k] for k in ("state", "hi", "p_point", "p_since", "ttf_h", "ttf_reason", "features") if k in r}}


@router.get("/{device_id}/twin")
async def twin_state(device_id: str):
    base, r = await _state(device_id)
    if "state" in base:
        return base
    out = {**base, "state": r.get("state")}
    if r.get("state") == "ok":
        out.update({"u_name": base["meta"]["u_name"], "u": r["u"], "expected": r["expected"],
                    "measured": r["measured"], "z_rms": r["z_rms"], "z_temp": r["z_temp"],
                    "history": list(_history.get(device_id, []))})
    return out


def rows_from_series(series: dict, u_name: str) -> list[dict]:
    """series = {sensor: {bucket_ts: value}} -> training rows. Only buckets that have the operating point and RMS."""
    rows = []
    key = "vibration" if u_name == FIXED else u_name       # fixed mode: one row per vibration bucket
    for ts in sorted(series.get(key, {})):
        row = {feat: series.get(sensor, {}).get(ts) for sensor, feat in FEATURE_SENSORS.items()}
        row["u"] = 1.0 if u_name == FIXED else series[u_name][ts]
        row["temp"] = series.get("temperature", {}).get(ts)
        if row["rms"] is None or row["u"] is None:
            continue
        if not all(math.isfinite(v) for v in (row["rms"], row["u"])):
            continue
        rows.append(row)
    return rows


def _fetch_series(device_id: str, sensors: list[str], minutes: int) -> dict:
    names = " or ".join(f'r.sensor == "{s}"' for s in sensors)
    flux = f"""
from(bucket: "{settings.influx_bucket}")
  |> range(start: -{minutes}m)
  |> filter(fn: (r) => r._measurement == "sensor_reading")
  |> filter(fn: (r) => r.device_id == "{device_id}")
  |> filter(fn: (r) => {names})
  |> aggregateWindow(every: {TRAIN_BUCKET_S}s, fn: last, createEmpty: false)
"""
    out: dict = {}
    for table in get_query_api().query(flux, org=settings.influx_org):
        for rec in table.records:
            out.setdefault(rec.values.get("sensor"), {})[int(rec.get_time().timestamp())] = rec.get_value()
    return out


@router.post("/{device_id}/engine/train")
async def train(device_id: str, minutes: int = Query(30, ge=5, le=1440)):
    _validate(device_id)
    device = await _device(device_id)
    sensors = device.get("sensors") or []
    u_name = operating_point(sensors, device.get("engine_u"))
    if u_name is None:
        return {"state": "not_enough_data", "reason": "device needs a 'vibration' sensor"}
    wanted = [s for s in {*FEATURE_SENSORS, u_name, "temperature"} if s in sensors and s != FIXED]
    try:
        series = await run_blocking(_fetch_series, device_id, wanted, minutes)
    except Exception as e:
        log.error(f"[engine] Influx query failed for {device_id}: {e}")
        raise HTTPException(500, "InfluxDB query failed")
    rows = rows_from_series(series, u_name)
    try:
        model = await run_blocking(EngineModel.train, rows, u_name, 0, None, _source_label(device), u_name != FIXED,
                                    FIXED_TOLERANCE if u_name == FIXED else 0.0)
    except NotEnoughData as e:
        return {"state": "not_enough_data", "n_rows": len(rows), "reason": str(e)}
    if u_name == FIXED:        # no speed to model: remember the healthy RMS level and its scatter instead
        rms = np.array([r["rms"] for r in rows], dtype=float)
        med = float(np.median(rms))
        model.meta["baseline"] = {"rms": med, "sd": max(1.4826 * float(np.median(np.abs(rms - med))), 0.03 * med)}
    await run_blocking(store.save, model, device_id)
    _models[device_id] = model
    _trackers.pop(device_id, None)
    _cache.pop(device_id, None)
    _history.pop(device_id, None)
    log.info(f"[engine] trained {device_id}: {len(rows)} healthy windows, u={u_name}")
    return {"state": "trained", "n_rows": len(rows), "meta": model.meta}
