import numpy as np
import pytest

from engine.engine_health import HealthMap, Tracker


def healthy_scores(n=2000, seed=0):
    return np.random.default_rng(seed).gamma(8.0, 0.02, n)      # skewed, like IF scores


def test_healthmap_typical_healthy_is_near_one():
    s = healthy_scores()
    hm = HealthMap(s)
    his = np.array([hm.hi(v) for v in s])
    assert np.median(his) > 0.9
    assert (his < 0.5).mean() < 0.08            # the edge is the healthy p95: about 5 % of healthy windows dip under 0.5


def test_healthmap_extreme_score_is_unhealthy_and_monotone():
    s = healthy_scores()
    hm = HealthMap(s)
    grid = np.linspace(0, s.max() * 3, 200)
    his = [hm.hi(v) for v in grid]
    assert his[-1] < 0.1
    assert all(a >= b - 1e-12 for a, b in zip(his, his[1:]))
    assert all(0.0 <= h <= 1.0 for h in his)


def test_healthmap_degenerate_scores_do_not_crash():
    hm = HealthMap(np.full(100, 0.3))           # zero spread
    assert hm.hi(0.3) == pytest.approx(1.0)
    assert hm.hi(0.9) < 0.1


def test_tracker_no_p_on_healthy_noise():
    s = healthy_scores()
    hm = HealthMap(s)
    tr = Tracker()
    rng = np.random.default_rng(1)
    fired = 0
    for i, v in enumerate(rng.choice(s, 500)):
        out = tr.update(i * 60.0, hm.hi(v))
        fired += out["p_point"]
    assert fired == 0


def test_tracker_p_point_on_drop():
    tr = Tracker()
    for i in range(20):
        assert not tr.update(i * 60.0, 0.95)["p_point"]
    out = None
    for j in range(8):
        out = tr.update((20 + j) * 60.0, 0.2)
    assert out["p_point"] is True
    assert out["p_since"] is not None


def test_p_point_clears_after_recovery():
    tr = Tracker()
    for i in range(10):
        tr.update(i * 60.0, 0.2)
    for i in range(10, 40):
        out = tr.update(i * 60.0, 0.95)
    assert out["p_point"] is False and out["p_since"] is None


def test_ttf_linear_decline():
    tr = Tracker()
    rng = np.random.default_rng(0)
    out = None
    for i in range(121):                        # 2 h, one window per minute, HI 0.6 -> 0.4
        hi = 0.6 - 0.2 * i / 120 + rng.normal(0, 0.003)
        out = tr.update(i * 60.0, hi)
    assert out["p_point"]
    assert out["ttf_h"] == pytest.approx(2.0, rel=0.25)
    assert out["ttf_reason"] is None


def test_ttf_none_when_flat():
    tr = Tracker()
    out = None
    for i in range(100):
        out = tr.update(i * 60.0, 0.3)
    assert out["p_point"]
    assert out["ttf_h"] is None
    assert out["ttf_reason"] == "no clear degradation trend"


def test_ttf_none_before_p():
    tr = Tracker()
    out = None
    for i in range(30):
        out = tr.update(i * 60.0, 0.95)
    assert out["ttf_h"] is None
    assert out["ttf_reason"] == "no degradation detected"


def test_ttf_zero_when_already_past_f():
    tr = Tracker()
    out = None
    for i in range(60):
        out = tr.update(i * 60.0, 0.1 - 0.0005 * i if i else 0.1)
    assert out["ttf_h"] == 0.0


def test_duplicate_timestamps_do_not_crash():
    tr = Tracker()
    for i in range(30):
        tr.update(1000.0, 0.3)
