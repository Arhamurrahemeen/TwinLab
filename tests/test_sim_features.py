import random
import statistics as st
import time

import simulator as sim


def mean_feat(load, ctrl, key, n=300, now_ms=None):
    random.seed(0)
    return st.mean(sim.feature_values(load, ctrl, now_ms or int(time.time() * 1000))[key] for _ in range(n))


def inj(name, since_ago_s, ramp_s=60, left_s=600):
    now = int(time.time() * 1000)
    return {"inject": {name: {"active": True, "until_ts": now + left_s * 1000,
                              "since_ts": now - since_ago_s * 1000, "ramp_s": ramp_s}}}


def test_healthy_rms_follows_load_power_law():
    lo, hi = mean_feat(12, {}, "rms"), mean_feat(24, {}, "rms")
    assert 2.0 < hi / lo < 3.0            # (24/12)^1.2 = 2.3


def test_base_vibration_slider_scales_rms():
    a = mean_feat(18, {"base_values": {"vibration": 0.05}}, "rms")
    b = mean_feat(18, {"base_values": {"vibration": 0.10}}, "rms")
    assert 1.8 < b / a < 2.2


def test_imbalance_ramp_raises_rms_and_a1x():
    h = {k: mean_feat(18, {}, k) for k in ("rms", "a1x")}
    f = {k: mean_feat(18, inj("imbalance", 600), k) for k in ("rms", "a1x")}
    assert f["rms"] > 2.5 * h["rms"] and f["a1x"] > 3 * h["a1x"]


def test_looseness_raises_a2x_a3x_kurtosis():
    h = {k: mean_feat(18, {}, k) for k in ("a2x", "a3x", "kurtosis")}
    f = {k: mean_feat(18, inj("looseness", 600), k) for k in ("a2x", "a3x", "kurtosis")}
    assert f["a2x"] > 4 * h["a2x"] and f["a3x"] > 4 * h["a3x"] and f["kurtosis"] > h["kurtosis"] + 2


def test_bearing_wear_raises_kurtosis_crest_resid():
    h = {k: mean_feat(18, {}, k) for k in ("kurtosis", "crest", "resid_frac")}
    f = {k: mean_feat(18, inj("bearing_wear", 600), k) for k in ("kurtosis", "crest", "resid_frac")}
    assert f["kurtosis"] > h["kurtosis"] + 4 and f["crest"] > h["crest"] + 1.5 and f["resid_frac"] > h["resid_frac"] + 0.25


def test_ramp_is_monotonic_and_capped():
    now = int(time.time() * 1000)
    vals = [sim.ramp({"inject": {"imbalance": {"active": True, "until_ts": now + 10**6, "since_ts": now - s * 1000, "ramp_s": 60}}},
                     "imbalance", now) for s in (0, 15, 30, 60, 600)]
    assert vals == sorted(vals) and vals[0] == 0 and vals[-1] == 1.0


def test_inactive_or_expired_injector_has_no_effect():
    now = int(time.time() * 1000)
    assert sim.ramp({}, "imbalance", now) == 0
    assert sim.ramp({"inject": {"imbalance": {"active": False, "until_ts": now + 10**6, "since_ts": now - 10**5}}}, "imbalance", now) == 0
    assert sim.ramp({"inject": {"imbalance": {"active": True, "until_ts": now - 1, "since_ts": now - 10**5}}}, "imbalance", now) == 0


def test_missing_since_ts_means_full_effect():
    now = int(time.time() * 1000)
    assert sim.ramp({"inject": {"imbalance": {"active": True, "until_ts": now + 10**6}}}, "imbalance", now) == 1.0


def test_feature_sensor_set_matches_engine_table():
    from engine.features import FEATURE_SENSORS
    assert set(sim.FEATURE_SENSOR_UNITS) == set(FEATURE_SENSORS)
    assert set(sim.feature_values(18, {}, 0)) == set(FEATURE_SENSORS.values())
