"""
Health index, P-point and time-to-F on top of the anomaly score.

HI is 1.0 for a typical healthy window and 0.5 at the edge of healthy (the healthy 95th percentile);
it falls towards 0 beyond that. P-point = HI (smoothed) below p_thresh in k of the last n windows.
Time to F = robust trend (Theil-Sen, numpy) of the smoothed HI, extrapolated to f_level, or an honest "no trend".
"""

from collections import deque

import numpy as np

SPREAD_FLOOR = 1e-6
EDGE_PERCENTILE = 95    # "edge of healthy". Isolation Forest scores are compressed and p99 of a small validation set is noisy;
                        # the P-point's k-of-n rule (not this per-window edge) is what keeps healthy false alarms near zero.
NEG_FRACTION = 0.8      # share of pairwise slopes that must be negative to call it a degradation trend
MIN_TREND_POINTS = 10


class HealthMap:
    """Maps an anomaly score (higher = worse) to a health index 0..1, calibrated on healthy validation scores."""

    def __init__(self, val_scores):
        s = np.asarray(val_scores, dtype=float)
        s = s[np.isfinite(s)]
        self.median = float(np.median(s))
        self.spread = max(float(np.percentile(s, EDGE_PERCENTILE)) - self.median, SPREAD_FLOOR)

    def hi(self, score: float) -> float:
        e = max((float(score) - self.median) / self.spread, 0.0)
        return float(1.0 / (1.0 + e * e))

    def to_dict(self) -> dict:
        return {"median": self.median, "spread": self.spread}

    @classmethod
    def from_dict(cls, d: dict) -> "HealthMap":
        m = cls.__new__(cls)
        m.median, m.spread = float(d["median"]), float(d["spread"])
        return m


def _slope_per_hour(ts: np.ndarray, hi: np.ndarray):
    """(median pairwise slope per hour, fraction of negative slopes) over distinct timestamps."""
    i, j = np.triu_indices(len(ts), k=1)
    dt = ts[j] - ts[i]
    ok = dt > 0
    if not ok.any():
        return None, 0.0
    slopes = (hi[j] - hi[i])[ok] / dt[ok]
    return float(np.median(slopes) * 3600.0), float((slopes < 0).mean())


class Tracker:
    def __init__(self, p_thresh=0.5, k=5, n=8, f_level=0.2, trend_window=60, ema=0.3):
        self.p_thresh, self.k, self.n = p_thresh, k, n
        self.f_level, self.trend_window, self.ema = f_level, trend_window, ema
        self._hi_s = None
        self._flags = deque(maxlen=n)
        self._hist = deque(maxlen=trend_window)      # (ts_s, smoothed hi)
        self._p_since = None

    def update(self, ts_s: float, hi: float) -> dict:
        self._hi_s = hi if self._hi_s is None else self.ema * hi + (1 - self.ema) * self._hi_s
        self._flags.append(self._hi_s < self.p_thresh)
        self._hist.append((float(ts_s), self._hi_s))
        p = sum(self._flags) >= self.k
        if p and self._p_since is None:
            self._p_since = float(ts_s)
        elif not p:
            self._p_since = None
        ttf, reason = self._ttf(p)
        return {"hi": round(self._hi_s, 4), "p_point": bool(p), "p_since": self._p_since,
                "ttf_h": ttf, "ttf_reason": reason}

    def _ttf(self, p: bool):
        if not p:
            return None, "no degradation detected"
        if self._hi_s <= self.f_level:
            return 0.0, None
        if len(self._hist) < MIN_TREND_POINTS:
            return None, "not enough data after the P-point"
        ts = np.array([t for t, _ in self._hist])
        hs = np.array([h for _, h in self._hist])
        slope, neg = _slope_per_hour(ts, hs)
        if slope is None or slope >= 0 or neg < NEG_FRACTION:
            return None, "no clear degradation trend"
        return float((self._hi_s - self.f_level) / -slope), None
