"""The rig firmware's feature code (vibfeat.h), compiled on the host, must match features.extract_xyz."""
import ctypes
import math
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pytest

from engine.features import FEATURES, extract_xyz

HERE = Path(__file__).resolve().parent
FS, N, LSB = 500.0, 512, 8192.0


@pytest.fixture(scope="module")
def lib(tmp_path_factory):
    cc = shutil.which("gcc") or shutil.which("cc") or shutil.which("clang")
    if not cc:
        pytest.skip("no C compiler on PATH")
    out = tmp_path_factory.mktemp("vf") / "vibfeat_host.dll"
    subprocess.run([cc, "-O2", "-shared", "-o", str(out), str(HERE / "vibfeat_host.c"), "-lm"], check=True)
    dll = ctypes.CDLL(str(out))
    dll.vf_extract.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_float, ctypes.c_float, ctypes.c_float,
                               ctypes.POINTER(ctypes.c_float)]
    return dll


def run_c(lib, raw, rpm):
    out = (ctypes.c_float * 8)()
    lib.vf_extract(raw.ctypes.data, len(raw), LSB, FS, rpm, out)
    return dict(zip(FEATURES, list(out)))


def make_raw(rpm, seed=0, amp=(0.05, 0.02, 0.03), harm=(1.0, 0.4, 0.15), noise=0.004):
    rng = np.random.default_rng(seed)
    t = np.arange(N) / FS
    f1 = max(rpm, 1) / 60.0
    ax = []
    for a, g in zip(amp, (0.02, -0.03, 1.0)):        # gravity mostly on z
        sig = sum(h * a * np.sin(2 * np.pi * (i + 1) * f1 * t + rng.uniform(0, 6.28)) for i, h in enumerate(harm))
        ax.append(g + sig + rng.normal(0, noise, N))
    return np.round(np.stack(ax, axis=1) * LSB).astype(np.int16)


@pytest.mark.parametrize("rpm,seed", [(1800, 0), (2400, 1), (3300, 2), (4010, 3), (1200, 4)])
def test_matches_python_reference(lib, rpm, seed):
    raw = make_raw(rpm, seed)
    c = run_c(lib, raw, rpm)
    py = extract_xyz(raw.astype(float) / LSB, FS, rpm)
    for k in FEATURES:
        assert math.isclose(c[k], py[k], rel_tol=3e-3, abs_tol=1e-5), (k, c[k], py[k])


def test_third_harmonic_above_nyquist_is_nan(lib):
    raw = make_raw(6000, 5)                           # 3x = 300 Hz > 0.95 * 250 Hz
    c = run_c(lib, raw, 6000)
    assert math.isfinite(c["a1x"]) and math.isfinite(c["a2x"]) and math.isnan(c["a3x"])


def test_no_rpm_gives_nan_harmonics_but_time_features(lib):
    raw = make_raw(1800, 6)
    for rpm in (0.0, -5.0):
        c = run_c(lib, raw, rpm)
        assert math.isnan(c["a1x"]) and math.isnan(c["resid_frac"]) and c["rms"] > 0


def test_flat_window_is_finite(lib):
    raw = np.zeros((N, 3), dtype=np.int16)
    raw[:, 2] = 8192                                   # gravity only, perfectly still
    c = run_c(lib, raw, 1800)
    assert c["rms"] == 0 and c["crest"] == 0 and c["kurtosis"] == 0
    assert all(not math.isinf(v) for v in c.values())
