import math

import numpy as np

from engine.features import FEATURES, FEATURE_SENSORS, extract, windows

FS = 3200.0


def sine(freq, amp=1.0, fs=FS, n=1600, phase=0.0):
    t = np.arange(n) / fs
    return amp * np.sin(2 * np.pi * freq * t + phase)


def test_pure_sine_rms_crest_kurtosis():
    f = extract(sine(50.0), FS, rpm=3000)
    assert math.isclose(f["rms"], 0.7071, rel_tol=0.02)
    assert math.isclose(f["crest"], 1.414, rel_tol=0.03)
    assert math.isclose(f["kurtosis"], 1.5, rel_tol=0.05)


def test_harmonic_amplitude_at_1x():
    f = extract(sine(50.0, amp=1.0), FS, rpm=3000)      # 3000 rpm = 50 Hz
    assert math.isclose(f["a1x"], 1.0, rel_tol=0.1)
    assert f["a2x"] < 0.05
    assert f["resid_frac"] < 0.05


def test_second_harmonic_lands_in_2x():
    x = sine(50.0, 1.0) + sine(100.0, 0.5)
    f = extract(x, FS, rpm=3000)
    assert math.isclose(f["a2x"], 0.5, rel_tol=0.1)


def test_dc_offset_removed():
    f = extract(sine(50.0) + 1.0, FS, rpm=3000)         # 1 g of gravity on top
    assert math.isclose(f["rms"], 0.7071, rel_tol=0.02)


def test_no_rpm_gives_nan_harmonics():
    f = extract(sine(50.0), FS, rpm=None)
    assert math.isnan(f["a1x"]) and math.isnan(f["a2x"]) and math.isnan(f["a3x"])
    assert math.isnan(f["resid_frac"])
    assert math.isfinite(f["rms"])


def test_zero_rpm_treated_as_no_rpm():
    f = extract(sine(50.0), FS, rpm=0)
    assert math.isnan(f["a1x"])


def test_zero_window_is_finite():
    f = extract(np.zeros(512), 500.0, rpm=1800)
    assert f["rms"] == 0 and f["crest"] == 0 and f["kurtosis"] == 0
    assert all(not math.isinf(v) for v in f.values())
    assert f["resid_frac"] == 0


def test_harmonic_above_nyquist_is_nan():
    f = extract(sine(100.0, fs=500.0, n=512), 500.0, rpm=6000)   # 1x = 100 Hz, 3x = 300 Hz > 250 Hz
    assert math.isfinite(f["a1x"]) and math.isfinite(f["a2x"])
    assert math.isnan(f["a3x"])


def test_windows_count_and_length():
    x = np.zeros(3200)
    ws = list(windows(x, FS, win_s=0.5, hop_s=0.25))
    assert len(ws) == 3          # starts at 0, 800, 1600 samples; the last ends exactly at 3200
    assert all(len(w) == 1600 for w in ws)


def test_feature_tables_consistent():
    assert set(FEATURE_SENSORS.values()) == set(FEATURES)
    assert FEATURE_SENSORS["vibration"] == "rms"


def test_three_axis_single_axis_equivalence():
    from engine.features import extract_xyz
    x = sine(50.0) + 0.3 * sine(100.0)
    a = extract(x, FS, rpm=3000)
    b = extract_xyz(np.stack([x, np.zeros_like(x), np.zeros_like(x)], axis=1), FS, rpm=3000)
    for k in FEATURES:
        assert math.isclose(a[k], b[k], rel_tol=1e-9, abs_tol=1e-12), k


def test_three_axis_energy_adds_across_axes():
    from engine.features import extract_xyz
    ax = sine(50.0, 1.0)
    one = extract_xyz(np.stack([ax, 0 * ax, 0 * ax], axis=1), FS, rpm=3000)
    two = extract_xyz(np.stack([ax, ax, 0 * ax], axis=1), FS, rpm=3000)
    assert math.isclose(two["rms"], one["rms"] * 2 ** 0.5, rel_tol=1e-6)
    assert math.isclose(two["a1x"], one["a1x"] * 2 ** 0.5, rel_tol=1e-6)
    assert math.isclose(two["peak"], one["peak"] * 2 ** 0.5, rel_tol=1e-6)


def test_bad_shapes_are_safe():
    from engine.features import extract_xyz
    assert extract_xyz(np.zeros((3, 3)), FS)["rms"] == 0
    assert extract_xyz(np.array([np.nan] * 30).reshape(10, 3), FS)["rms"] == 0
