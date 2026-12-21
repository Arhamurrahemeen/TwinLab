import time

import numpy as np
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

import health
from engine import store
from engine.pipeline import EngineModel
from routers import engine as er
from test_forest_pipeline import make_rows


class FakeDevices:
    def __init__(self, docs):
        self.docs = docs

    async def find_one(self, q, proj=None):
        return self.docs.get(q["device_id"])


class FakeDb:
    def __init__(self, docs):
        self.devices = FakeDevices(docs)


DEVICE = {"device_id": "TL-T1", "source": "hardware", "sensors": ["vibration", "temperature", "rpm", "vib_1x"]}


@pytest.fixture
def client(monkeypatch, tmp_path):
    monkeypatch.setattr(store, "MODEL_DIR", tmp_path)
    monkeypatch.setattr(er, "get_db", lambda: FakeDb({"TL-T1": DEVICE}))
    for d in (er._models, er._trackers, er._cache, er._history, health.last_known):
        d.clear()
    app = FastAPI()
    app.include_router(er.router, prefix="/devices")
    return TestClient(app)


def readings(rpm=2400.0, rms=0.0115, now_ms=None, **extra):
    now = now_ms or int(time.time() * 1000)
    base = {"vibration": rms, "temperature": 34.6, "rpm": rpm, "vib_peak": rms * 3.2, "vib_crest": 3.2,
            "vib_kurtosis": 3.0, "vib_1x": rms * 1.3, "vib_2x": rms * 0.2, "vib_3x": rms * 0.1, "vib_resid": 0.1}
    base.update(extra)
    return {k: {"value": v, "unit": "", "ts": now, "rx": now} for k, v in base.items()}


def train_model(tmp_dir_client=None):
    model = EngineModel.train(make_rows(600), "rpm", source="real")
    store.save(model, "TL-T1")
    return model


def test_bad_id_400(client):
    assert client.get("/devices/bad$id/engine").status_code == 400


def test_unknown_device_404(client):
    assert client.get("/devices/NOPE/engine").status_code == 404


def test_untrained(client):
    health.last_known["TL-T1"] = readings()
    r = client.get("/devices/TL-T1/engine").json()
    assert r["state"] == "untrained" and r["source"] == "real"


def test_no_signal_when_stale_never_returns_old_hi(client):
    train_model()
    old = int(time.time() * 1000) - (health.STALE_S + 30) * 1000
    health.last_known["TL-T1"] = readings(now_ms=old)
    r = client.get("/devices/TL-T1/engine").json()
    assert r["state"] == "no_signal" and "hi" not in r


def test_no_signal_when_no_readings(client):
    train_model()
    assert client.get("/devices/TL-T1/engine").json()["state"] == "no_signal"


def test_idle_when_not_running(client):
    train_model()
    health.last_known["TL-T1"] = readings(rpm=0.0)
    assert client.get("/devices/TL-T1/engine").json()["state"] == "idle"


def test_ok_returns_health_index_and_twin(client):
    train_model()
    health.last_known["TL-T1"] = readings(rpm=2400.0, rms=0.002 * 2.4 ** 2)
    e = client.get("/devices/TL-T1/engine").json()
    assert e["state"] == "ok" and 0.0 <= e["hi"] <= 1.0 and e["p_point"] is False
    t = client.get("/devices/TL-T1/twin").json()
    assert t["state"] == "ok" and t["u_name"] == "rpm" and t["expected"]["rms"] > 0
    assert t["measured"]["rms"] == pytest.approx(0.002 * 2.4 ** 2)


def test_faulty_reading_scores_lower_than_healthy(client):
    train_model()
    health.last_known["TL-T1"] = readings(rpm=2400.0, rms=0.002 * 2.4 ** 2)
    good = client.get("/devices/TL-T1/engine").json()["hi"]
    er._cache.clear(); er._trackers.clear()
    health.last_known["TL-T1"] = readings(rpm=2400.0, rms=0.002 * 2.4 ** 2 * 3)
    bad = client.get("/devices/TL-T1/engine").json()["hi"]
    assert bad < good


def test_same_window_is_not_scored_twice(client):
    train_model()
    health.last_known["TL-T1"] = readings(rpm=2400.0, rms=0.0115)
    client.get("/devices/TL-T1/engine")
    client.get("/devices/TL-T1/engine")
    client.get("/devices/TL-T1/twin")
    assert len(er._history["TL-T1"]) == 1


def test_row_from_last_known_missing_temp_and_features():
    row = er.row_from_last_known({"vibration": {"value": 0.01}, "rpm": {"value": 1800.0}}, "rpm")
    assert row["rms"] == 0.01 and row["u"] == 1800.0 and row["temp"] is None and row["a1x"] is None


def test_train_not_enough_data_returns_state_not_500(client, monkeypatch):
    monkeypatch.setattr(er, "_fetch_series", lambda *a: {"vibration": {1: 0.01}, "rpm": {1: 1800.0}})
    r = client.post("/devices/TL-T1/engine/train?minutes=30")
    assert r.status_code == 200 and r.json()["state"] == "not_enough_data"


def test_train_success_saves_and_then_scores(client, monkeypatch):
    rows = make_rows(300, seed=3)
    series = {"vibration": {}, "rpm": {}, "temperature": {}, "vib_1x": {}, "vib_peak": {}, "vib_crest": {},
              "vib_kurtosis": {}, "vib_2x": {}, "vib_3x": {}, "vib_resid": {}}
    keymap = {"vibration": "rms", "rpm": "u", "temperature": "temp", "vib_1x": "a1x", "vib_peak": "peak",
              "vib_crest": "crest", "vib_kurtosis": "kurtosis", "vib_2x": "a2x", "vib_3x": "a3x", "vib_resid": "resid_frac"}
    for i, r in enumerate(rows):
        for sensor, feat in keymap.items():
            series[sensor][1000 + 2 * i] = r[feat]
    monkeypatch.setattr(er, "_fetch_series", lambda *a: series)
    r = client.post("/devices/TL-T1/engine/train?minutes=30").json()
    assert r["state"] == "trained" and r["n_rows"] == 300
    assert store.load("TL-T1") is not None
    health.last_known["TL-T1"] = readings(rpm=2400.0, rms=0.0115)
    assert client.get("/devices/TL-T1/engine").json()["state"] == "ok"


def test_train_needs_vibration_and_operating_point(client, monkeypatch):
    monkeypatch.setattr(er, "get_db", lambda: FakeDb({"TL-T1": {**DEVICE, "sensors": ["temperature"]}}))
    r = client.post("/devices/TL-T1/engine/train?minutes=30").json()
    assert r["state"] == "not_enough_data"


def test_rows_from_series_skips_buckets_without_rms_or_u():
    rows = er.rows_from_series({"rpm": {1: 1800.0, 2: 1800.0, 3: float("nan")}, "vibration": {1: 0.01, 3: 0.01}}, "rpm")
    assert len(rows) == 1


def test_concurrent_polls_score_a_window_once(client):
    """The dashboard polls /engine and /twin at the same time: the same window must not advance the tracker twice."""
    import threading
    model = train_model()
    rd = readings(rpm=2400.0, rms=0.0115)
    last_rx = max(r["rx"] for r in rd.values())
    barrier = threading.Barrier(8)

    def go():
        barrier.wait()
        er._assess("TL-T1", model, rd, last_rx)

    ts = [threading.Thread(target=go) for _ in range(8)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert len(er._history["TL-T1"]) == 1
    assert len(er._trackers["TL-T1"]._hist) == 1


def test_training_query_samples_raw_values_not_means():
    """Live scoring sees one raw window at a time, so training must too: averaging makes training look less noisy
    than live and every healthy live window then reads as anomalous."""
    import inspect
    src = inspect.getsource(er)
    assert "fn: last" in src and "fn: mean" not in src


# ---- fixed-speed machines (no rpm / load sensor, e.g. the rig with no usable tach) ----
FIXED_DEVICE = {"device_id": "TL-T1", "source": "hardware",
                "sensors": ["vibration", "temperature", "vib_peak", "vib_crest", "vib_kurtosis"]}
FIXED_KEYMAP = {"vibration": "rms", "vib_peak": "peak", "vib_crest": "crest", "vib_kurtosis": "kurtosis"}


def _fixed_series(n=300, rms=0.40, seed=5):
    rng = np.random.default_rng(seed)
    series = {s: {} for s in FIXED_KEYMAP}
    series["temperature"] = {}
    for i in range(n):
        v = rms * float(np.exp(rng.normal(0, 0.03)))
        series["vibration"][1000 + 2 * i] = v
        series["vib_peak"][1000 + 2 * i] = v * 1.5
        series["vib_crest"][1000 + 2 * i] = 1.5 + float(rng.normal(0, 0.02))
        series["vib_kurtosis"][1000 + 2 * i] = 1.0 + float(rng.normal(0, 0.02))
        series["temperature"][1000 + 2 * i] = 24.7 + float(rng.normal(0, 0.1))
    return series


@pytest.fixture
def fixed_client(client, monkeypatch):
    monkeypatch.setattr(er, "get_db", lambda: FakeDb({"TL-T1": FIXED_DEVICE}))
    return client


def test_rows_from_series_fixed_mode_uses_constant_operating_point():
    rows = er.rows_from_series(_fixed_series(5), er.FIXED)
    assert len(rows) == 5 and all(r["u"] == 1.0 and r["rms"] > 0 for r in rows)


def test_fixed_device_trains_without_rpm_or_load_sensor(fixed_client, monkeypatch):
    monkeypatch.setattr(er, "_fetch_series", lambda *a: _fixed_series())
    r = fixed_client.post("/devices/TL-T1/engine/train?minutes=30").json()
    assert r["state"] == "trained" and r["meta"]["u_name"] == "fixed" and r["meta"]["uses_twin"] is False
    assert r["meta"]["uses_temp"] is False                      # ambient temperature must not feed the model
    assert r["meta"]["baseline"]["rms"] == pytest.approx(0.40, rel=0.05)


def test_fixed_device_scores_healthy_and_fault(fixed_client, monkeypatch):
    monkeypatch.setattr(er, "_fetch_series", lambda *a: _fixed_series())
    fixed_client.post("/devices/TL-T1/engine/train?minutes=30")
    health.last_known["TL-T1"] = readings(rpm=0.0, rms=0.40, vib_peak=0.6, vib_crest=1.5, vib_kurtosis=1.0)
    ok = fixed_client.get("/devices/TL-T1/engine").json()
    assert ok["state"] == "ok" and ok["p_point"] is False
    t = fixed_client.get("/devices/TL-T1/twin").json()
    assert t["u_name"] == "fixed" and t["expected"]["rms"] == pytest.approx(0.40, rel=0.05) and abs(t["z_rms"]) < 3
    er._cache.clear(); er._trackers.clear()
    health.last_known["TL-T1"] = readings(rpm=0.0, rms=0.80, vib_peak=1.2, vib_crest=1.5, vib_kurtosis=1.0)
    bad = fixed_client.get("/devices/TL-T1/engine").json()
    assert bad["hi"] < ok["hi"]
    assert fixed_client.get("/devices/TL-T1/twin").json()["z_rms"] > 5


def test_device_with_no_vibration_still_not_enough_data(client, monkeypatch):
    monkeypatch.setattr(er, "get_db", lambda: FakeDb({"TL-T1": {**DEVICE, "sensors": ["temperature"]}}))
    assert client.post("/devices/TL-T1/engine/train?minutes=30").json()["state"] == "not_enough_data"


def test_engine_u_override_makes_fixed_mode_even_when_rpm_is_published(client, monkeypatch):
    """The rig shows rpm on the dashboard but its tach is unusable: engine_u='fixed' keeps the engine off it."""
    dev = {**DEVICE, "engine_u": "fixed"}                       # sensors include rpm
    monkeypatch.setattr(er, "get_db", lambda: FakeDb({"TL-T1": dev}))
    monkeypatch.setattr(er, "_fetch_series", lambda *a: _fixed_series())
    r = client.post("/devices/TL-T1/engine/train?minutes=30").json()
    assert r["state"] == "trained" and r["meta"]["u_name"] == "fixed"


def test_operating_point_defaults_unchanged():
    assert er.operating_point(["vibration", "rpm"]) == "rpm"
    assert er.operating_point(["vibration", "load_current"]) == "load_current"
    assert er.operating_point(["vibration"]) == "fixed"
    assert er.operating_point(["vibration", "rpm"], "load_current") == "rpm"       # override must name a published sensor
    assert er.operating_point(["vibration", "rpm"], "bogus") == "rpm"
    assert er.operating_point(["temperature"]) is None


def test_fixed_speed_training_applies_a_drift_tolerance(fixed_client, monkeypatch):
    monkeypatch.setattr(er, "_fetch_series", lambda *a: _fixed_series())
    meta = fixed_client.post("/devices/TL-T1/engine/train?minutes=30").json()["meta"]
    assert meta["tolerance"] == er.FIXED_TOLERANCE > 0


def test_speed_twin_training_has_no_tolerance(client, monkeypatch):
    rows = make_rows(300, seed=3)
    keymap = {"vibration": "rms", "rpm": "u", "temperature": "temp", "vib_1x": "a1x", "vib_peak": "peak",
              "vib_crest": "crest", "vib_kurtosis": "kurtosis", "vib_2x": "a2x", "vib_3x": "a3x", "vib_resid": "resid_frac"}
    series = {s: {1000 + 2 * i: r[f] for i, r in enumerate(rows)} for s, f in keymap.items()}
    monkeypatch.setattr(er, "_fetch_series", lambda *a: series)
    assert client.post("/devices/TL-T1/engine/train?minutes=30").json()["meta"]["tolerance"] == 0.0
