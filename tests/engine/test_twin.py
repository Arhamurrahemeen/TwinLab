import numpy as np
import pytest

from engine.twin import NotEnoughData, Twin


def healthy(n=200, seed=0, k=0.002, b=2.0, noise=0.03):
    rng = np.random.default_rng(seed)
    u = rng.uniform(1000, 4000, n)
    rms = k * (u / 1000) ** b * np.exp(rng.normal(0, noise, n))
    temp = 25 + 0.004 * u + 1e-6 * u ** 2 + rng.normal(0, 0.3, n)
    return u, rms, temp


def test_recovers_power_law():
    u, rms, temp = healthy()
    tw = Twin.fit(u, rms, temp)
    for uu in (1500.0, 2500.0, 3500.0):
        exp = 0.002 * (uu / 1000) ** 2
        assert tw.predict(uu)["rms"] == pytest.approx(exp, rel=0.06)


def test_residual_small_on_heldout_healthy():
    u, rms, temp = healthy(seed=0)
    tw = Twin.fit(u, rms, temp)
    u2, rms2, temp2 = healthy(seed=1)
    z = np.array([tw.residuals(a, b, c)["z_rms"] for a, b, c in zip(u2, rms2, temp2)])
    assert abs(z.mean()) < 0.3 and z.std() < 1.5


def test_fault_gives_large_z():
    u, rms, temp = healthy()
    tw = Twin.fit(u, rms, temp)
    r = tw.residuals(2500.0, 3 * tw.predict(2500.0)["rms"], tw.predict(2500.0)["temp"] + 12)
    assert r["z_rms"] > 5 and r["z_temp"] > 5


def test_temp_quadratic_fit():
    u, rms, temp = healthy()
    tw = Twin.fit(u, rms, temp)
    assert tw.predict(3000.0)["temp"] == pytest.approx(25 + 12 + 9, abs=1.0)


def test_without_temp():
    u, rms, _ = healthy()
    tw = Twin.fit(u, rms)
    assert tw.predict(2000.0)["temp"] is None
    assert tw.residuals(2000.0, 0.01, None)["z_temp"] is None


def test_raises_below_min_rows():
    u, rms, temp = healthy(n=10)
    with pytest.raises(NotEnoughData):
        Twin.fit(u, rms, temp)


def test_raises_single_operating_point():
    rng = np.random.default_rng(0)
    u = 1800 + rng.normal(0, 3, 200)
    rms = 0.01 + rng.normal(0, 0.0005, 200)
    with pytest.raises(NotEnoughData):
        Twin.fit(u, rms)


def test_ignores_nonpositive_and_nan_rows():
    u, rms, temp = healthy()
    u[:5] = 0
    rms[5:10] = np.nan
    Twin.fit(u, rms, temp)


def test_zero_rms_does_not_blow_up():
    u, rms, temp = healthy()
    tw = Twin.fit(u, rms, temp)
    z = tw.residuals(2000.0, 0.0, None)["z_rms"]
    assert np.isfinite(z)


def test_roundtrip_dict():
    u, rms, temp = healthy()
    tw = Twin.fit(u, rms, temp)
    tw2 = Twin.from_dict(tw.to_dict())
    assert tw2.predict(2200.0) == tw.predict(2200.0)
