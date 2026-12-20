"""
Feature layer: one window of acceleration -> a sample-rate-agnostic feature dict.

The same function runs on CWRU windows, simulator/rig windows and is the reference the
rig firmware port is checked against. Pure numpy, no I/O.
"""

from typing import Iterator

import numpy as np

FEATURES = ["rms", "peak", "crest", "kurtosis", "a1x", "a2x", "a3x", "resid_frac"]

# MQTT sensor name -> feature name. "vibration" stays the plain RMS the rest of TwinLab already uses.
FEATURE_SENSORS = {
    "vibration": "rms",
    "vib_peak": "peak",
    "vib_crest": "crest",
    "vib_kurtosis": "kurtosis",
    "vib_1x": "a1x",
    "vib_2x": "a2x",
    "vib_3x": "a3x",
    "vib_resid": "resid_frac",
}

NYQUIST_MARGIN = 0.95   # harmonics above this fraction of Nyquist are not trusted
BIN_TOL = 2             # +-2 FFT bins around a harmonic (Hann main lobe)
HANN_ENBW = 1.5         # Hann equivalent noise bandwidth in bins


def extract(x: np.ndarray, fs: float, rpm: float | None = None) -> dict[str, float]:
    """Features of one single-axis window. x in g (any DC/gravity is removed), fs in Hz, rpm = speed or None."""
    return extract_xyz(np.asarray(x, dtype=float)[:, None], fs, rpm)


def extract_xyz(a: np.ndarray, fs: float, rpm: float | None = None) -> dict[str, float]:
    """
    Features of one window with n_axes columns (the rig's MPU6050 gives 3). With one axis this is the plain
    single-axis definition. Multi-axis: rms = sqrt(sum of axis variances); peak = max |deviation vector|;
    kurtosis = sum(axis 4th moments) / (sum of variances)^2; harmonic amplitude = sqrt(sum of axis amplitude^2).
    This is the reference the rig firmware (vibfeat.h) is tested against.
    """
    a = np.asarray(a, dtype=float)
    out = {k: float("nan") for k in FEATURES}
    if a.ndim != 2 or a.shape[0] < 8 or not np.all(np.isfinite(a)):
        # An unusable window is reported as zeros of the time-domain features, harmonics unknown.
        for k in ("rms", "peak", "crest", "kurtosis"):
            out[k] = 0.0
        return out
    n = a.shape[0]
    a = a - a.mean(axis=0)
    power = float(np.mean(np.sum(a * a, axis=1)))                # sum of axis variances
    rms = power ** 0.5
    out["rms"] = rms
    out["peak"] = float(np.max(np.sqrt(np.sum(a * a, axis=1))))
    out["crest"] = out["peak"] / rms if rms > 1e-12 else 0.0
    out["kurtosis"] = float(np.sum(np.mean(a ** 4, axis=0)) / power ** 2) if power > 1e-18 else 0.0

    if not rpm or rpm <= 0:
        return out                                   # harmonics + resid_frac stay NaN

    w = np.hanning(n)
    wsum = w.sum()
    spec = np.fft.rfft(a * w[:, None], axis=0)
    p = np.sum(np.abs(spec) ** 2, axis=1)            # per-bin power summed over axes
    p[0] = 0.0                                       # DC
    total = 0.5 * n * float(np.sum((a * w[:, None]) ** 2))   # Parseval: positive-frequency power, no full FFT needed
    df = fs / n
    f1 = rpm / 60.0
    mask = np.zeros(len(p), dtype=bool)
    for order, key in ((1, "a1x"), (2, "a2x"), (3, "a3x")):
        f = order * f1
        if f > NYQUIST_MARGIN * fs / 2:
            continue                                 # stays NaN
        c = int(round(f / df))
        lo, hi = max(1, c - BIN_TOL), min(len(p), c + BIN_TOL + 1)
        scale = (2.0 / wsum) ** 2                    # |X|^2 -> amplitude^2 (a sine of amplitude a gives HANN_ENBW * a^2 over the lobe)
        out[key] = float(np.sqrt(p[lo:hi].sum() * scale / HANN_ENBW))
        mask[lo:hi] = True
    out["resid_frac"] = 0.0 if total <= 1e-18 else float(np.clip(1.0 - p[mask].sum() / total, 0.0, 1.0))
    return out


def windows(x: np.ndarray, fs: float, win_s: float, hop_s: float | None = None) -> Iterator[np.ndarray]:
    """Consecutive windows of win_s seconds, advancing hop_s seconds (default: no overlap). Drops a short tail."""
    win = int(round(win_s * fs))
    hop = int(round((hop_s if hop_s else win_s) * fs))
    if win <= 0 or hop <= 0:
        return
    for start in range(0, len(x) - win + 1, hop):
        yield x[start:start + win]
