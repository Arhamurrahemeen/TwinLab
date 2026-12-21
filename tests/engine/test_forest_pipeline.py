import math

import numpy as np
import pytest

from engine import store
from engine.forest import AnomalyModel
from engine.pipeline import EngineModel
from engine.twin import NotEnoughData


def make_rows(n=400, seed=0, fault=None, with_temp=True):
    rng = np.random.default_rng(seed)
    rows = []
    for i in range(n):
        u = float(rng.uniform(1000, 4000))
        rms = 0.002 * (u / 1000) ** 2 * math.exp(rng.normal(0, 0.03))
        r = {"rms": rms, "peak": rms * (3.2 + rng.normal(0, 0.1)), "crest": 3.2 + rng.normal(0, 0.1),
             "kurtosis": 3.0 + rng.normal(0, 0.1), "a1x": rms * 1.3 * (1 + rng.normal(0, 0.03)),
             "a2x": rms * 0.2, "a3x": rms * 0.1, "resid_frac": 0.1 + rng.normal(0, 0.01), "u": u}
        if with_temp:
            r["temp"] = 25 + 0.004 * u + rng.normal(0, 0.3)
        if fault == "imbalance":
            r["rms"] *= 2.5
            r["peak"] *= 2.5
            r["a1x"] *= 3.0
        rows.append(r)
    return rows


def test_anomaly_scores_outliers_higher():
    rng = np.random.default_rng(0)
    X = rng.normal(0, 1, (500, 4))
    m = AnomalyModel().fit(X)
    far = rng.normal(0, 1, (100, 4)) + 6
    assert m.score(far).mean() > m.score(X).mean() + 0.1


def test_train_and_score_healthy_vs_fault():
    model = EngineModel.train(make_rows(600), "rpm")
    healthy = [model.assess(r)["hi_raw"] for r in make_rows(200, seed=1)]
    faulty = [model.assess(r)["hi_raw"] for r in make_rows(200, seed=2, fault="imbalance")]
    assert np.median(healthy) > 0.8
    assert np.median(faulty) < 0.4
    assert (np.array(faulty) < 0.5).mean() > 0.95           # a 2.5x vibration jump is caught in (almost) every window
    assert (np.array(healthy) < 0.5).mean() < 0.12          # healthy edge is the p95, so ~5 % of windows dip below 0.5


def test_missing_feature_is_imputed():
    model = EngineModel.train(make_rows(400), "rpm")
    r = make_rows(1, seed=5)[0]
    r["a2x"] = float("nan")
    r["kurtosis"] = None
    out = model.assess(r)
    assert out["state"] == "ok" and 0.0 <= out["hi_raw"] <= 1.0


def test_missing_temp_ok_when_trained_without_temp():
    model = EngineModel.train(make_rows(400, with_temp=False), "load_current")
    r = make_rows(1, seed=6, with_temp=False)[0]
    assert model.assess(r)["state"] == "ok"
    assert model.assess(r)["z_temp"] is None


def test_missing_temp_when_trained_with_temp_is_tolerated():
    model = EngineModel.train(make_rows(400), "rpm")
    r = make_rows(1, seed=7)[0]
    r.pop("temp")
    assert model.assess(r)["state"] == "ok"


def test_idle_when_u_missing_or_zero():
    model = EngineModel.train(make_rows(400), "rpm")
    r = make_rows(1)[0]
    assert model.assess({**r, "u": 0})["state"] == "idle"
    assert model.assess({**r, "u": None})["state"] == "idle"
    r2 = dict(r)
    r2.pop("u")
    assert model.assess(r2)["state"] == "idle"


def test_train_too_few_rows_raises():
    with pytest.raises(NotEnoughData):
        EngineModel.train(make_rows(20), "rpm")


def test_save_load_roundtrip(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "MODEL_DIR", tmp_path)
    model = EngineModel.train(make_rows(400), "rpm")
    store.save(model, "TL-TEST")
    again = store.load("TL-TEST")
    r = make_rows(1, seed=9)[0]
    assert again.assess(r)["hi_raw"] == pytest.approx(model.assess(r)["hi_raw"])


def test_load_missing_returns_none(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "MODEL_DIR", tmp_path)
    assert store.load("NOPE") is None


def test_bad_device_id_rejected():
    for bad in ("../x", "a/b", "", "a b"):
        with pytest.raises(ValueError):
            store.load(bad)


def test_twin_removes_speed_dependence_from_forest_inputs():
    """A healthy window at the top of the speed range must not look anomalous just because rms is large there."""
    model = EngineModel.train(make_rows(600), "rpm")
    hi_speed = make_rows(1, seed=21)[0]
    hi_speed.update(u=3950.0, rms=0.002 * 3.95 ** 2, peak=0.002 * 3.95 ** 2 * 3.2, a1x=0.002 * 3.95 ** 2 * 1.3,
                    a2x=0.002 * 3.95 ** 2 * 0.2, a3x=0.002 * 3.95 ** 2 * 0.1)
    assert model.assess(hi_speed)["hi_raw"] > 0.5


def _tight_rows(n, rms=0.164, shift=1.0, seed=0):
    """A real fixed-speed machine: very steady (0.5 % scatter), but slowly drifting while it warms up."""
    rng = np.random.default_rng(seed)
    out = []
    for _ in range(n):
        j = lambda: float(np.exp(rng.normal(0, 0.005)))
        out.append({"u": 1.0, "rms": rms * shift * j(), "peak": rms * 1.9 * shift * j(), "crest": 1.88 * shift * j(),
                    "kurtosis": 1.22 * shift * j(), "a1x": None, "a2x": None, "a3x": None, "resid_frac": None, "temp": None})
    return out


def _below_half(model, rows):
    return float(np.mean([model.assess(r)["hi_raw"] < 0.5 for r in rows]))


def test_tolerance_absorbs_slow_drift_but_not_a_fault():
    train = _tight_rows(300, seed=1)
    drifted = _tight_rows(200, shift=1.03, seed=2)          # 3 % warm-up drift: still healthy
    faulty = [{**r, "rms": r["rms"] * 1.5, "peak": r["peak"] * 1.5, "crest": r["crest"] * 1.2, "kurtosis": r["kurtosis"] * 1.3}
              for r in _tight_rows(200, seed=3)]
    strict = EngineModel.train(train, "fixed", use_twin=False)
    tolerant = EngineModel.train(train, "fixed", use_twin=False, tolerance=0.05)
    assert _below_half(strict, drifted) > 0.5                # documents the problem: a tight model false-alarms on drift
    assert _below_half(tolerant, drifted) < 0.15
    assert _below_half(tolerant, faulty) > 0.9


def test_tolerance_zero_is_the_old_behaviour():
    train = _tight_rows(200, seed=4)
    a = EngineModel.train(train, "fixed", use_twin=False, seed=0)
    b = EngineModel.train(train, "fixed", use_twin=False, seed=0, tolerance=0.0)
    probe = _tight_rows(20, seed=5)
    assert [a.assess(r)["hi_raw"] for r in probe] == [b.assess(r)["hi_raw"] for r in probe]
