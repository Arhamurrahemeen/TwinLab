"""
Per-asset digital twin: expected vibration RMS and temperature at the current operating point,
fitted from healthy data only. The residual (measured vs expected, in healthy standard deviations)
is what the anomaly engine looks at, so a load or speed change is not mistaken for a fault.

Operating point u = running speed (rpm) when the asset publishes it, else load current (A).
"""

import numpy as np


class NotEnoughData(Exception):
    """Not enough (or not varied enough) healthy data to fit a twin."""


SIGMA_FLOOR_RMS = 0.03    # 3 % in log space: below this, healthy scatter is just measurement noise
SIGMA_FLOOR_TEMP = 0.1    # deg C
MIN_SPREAD = 0.05         # (p95 - p5) / median of u must exceed this, else it is one operating point
RIDGE = 1e-3


class Twin:
    def __init__(self, ln_a, b, sigma_rms, u_mean, u_std, temp_coef=None, sigma_temp=None):
        self.ln_a, self.b, self.sigma_rms = float(ln_a), float(b), float(sigma_rms)
        self.u_mean, self.u_std = float(u_mean), float(u_std)
        self.temp_coef = None if temp_coef is None else [float(c) for c in temp_coef]
        self.sigma_temp = None if sigma_temp is None else float(sigma_temp)

    @classmethod
    def fit(cls, u, rms, temp=None, min_rows: int = 30) -> "Twin":
        u = np.asarray(u, dtype=float)
        rms = np.asarray(rms, dtype=float)
        ok = np.isfinite(u) & np.isfinite(rms) & (u > 0) & (rms > 0)
        if ok.sum() < min_rows:
            raise NotEnoughData(f"need at least {min_rows} healthy windows, have {int(ok.sum())}")
        uu, rr = u[ok], rms[ok]
        p5, p50, p95 = np.percentile(uu, [5, 50, 95])
        if (p95 - p5) / p50 < MIN_SPREAD:
            raise NotEnoughData("healthy data covers a single operating point; run at several speeds/loads")

        b, ln_a = np.polyfit(np.log(uu), np.log(rr), 1)
        sigma_rms = max(float(np.std(np.log(rr) - (ln_a + b * np.log(uu)))), SIGMA_FLOOR_RMS)

        u_mean, u_std = float(uu.mean()), float(uu.std()) or 1.0
        temp_coef = sigma_temp = None
        if temp is not None:
            t = np.asarray(temp, dtype=float)
            tok = ok & np.isfinite(t)
            if tok.sum() >= min_rows:
                s = (u[tok] - u_mean) / u_std
                A = np.stack([np.ones_like(s), s, s * s], axis=1)
                coef = np.linalg.solve(A.T @ A + RIDGE * np.eye(3), A.T @ t[tok])
                temp_coef = coef
                sigma_temp = max(float(np.std(t[tok] - A @ coef)), SIGMA_FLOOR_TEMP)
        return cls(ln_a, b, sigma_rms, u_mean, u_std, temp_coef, sigma_temp)

    def _temp_exp(self, u: float):
        if self.temp_coef is None:
            return None
        s = (u - self.u_mean) / self.u_std
        c = self.temp_coef
        return c[0] + c[1] * s + c[2] * s * s

    def _rms_exp(self, u: float) -> float:
        return float(np.exp(self.ln_a + self.b * np.log(max(u, 1e-9))))

    def predict(self, u: float) -> dict:
        return {"rms": self._rms_exp(u), "temp": self._temp_exp(u)}

    def residuals(self, u: float, rms: float, temp: float | None) -> dict:
        z_rms = float(np.log(max(rms, 1e-9) / self._rms_exp(u)) / self.sigma_rms)
        te = self._temp_exp(u)
        z_temp = None if (temp is None or te is None or not np.isfinite(temp)) else float((temp - te) / self.sigma_temp)
        return {"z_rms": z_rms, "z_temp": z_temp}

    def to_dict(self) -> dict:
        return {"ln_a": self.ln_a, "b": self.b, "sigma_rms": self.sigma_rms, "u_mean": self.u_mean,
                "u_std": self.u_std, "temp_coef": self.temp_coef, "sigma_temp": self.sigma_temp}

    @classmethod
    def from_dict(cls, d: dict) -> "Twin":
        return cls(d["ln_a"], d["b"], d["sigma_rms"], d["u_mean"], d["u_std"], d.get("temp_coef"), d.get("sigma_temp"))
