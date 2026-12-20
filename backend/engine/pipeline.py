"""
EngineModel = twin + anomaly model + health map for one asset.

A row is a dict: the FEATURES (any may be missing/NaN), "u" (operating point: rpm or load current), "temp" (optional).
Train on healthy rows only. assess() scores one live row.
"""

from datetime import datetime, timezone

import numpy as np

from .engine_health import HealthMap
from .features import FEATURES
from .forest import AnomalyModel
from .twin import NotEnoughData, Twin

ROW_KEYS = FEATURES + ["u", "temp"]

# With a twin, the forest sees operating-point-free columns: shape ratios + the twin residuals (z_rms carries "too much
# vibration for this speed/load"). Raw rms/peak/a1x swing 16x across the speed range and would only dilute the signal.
# Without a twin (public datasets at near-constant speed) it sees the raw features.
SHAPE_COLS = ["crest", "kurtosis", "a1x/rms", "a2x/rms", "a3x/rms", "resid_frac"]
BLOCK = 20          # rows per block when splitting train/validation (keeps neighbouring windows together)


def _col(rows, key):
    if "/" in key:                                   # ratio column, e.g. "a1x/rms"
        num, den = key.split("/")
        n, d = _col(rows, num), _col(rows, den)
        with np.errstate(divide="ignore", invalid="ignore"):
            return np.where(d > 1e-12, n / d, np.nan)
    return np.array([r.get(key, np.nan) if r.get(key) is not None else np.nan for r in rows], dtype=float)


def _split(n: int):
    """Block-interleaved split: every 4th block is validation, so both halves cover the whole operating range."""
    blocks = np.arange(n) // BLOCK
    val = (blocks % 4) == 3
    return ~val, val


class EngineModel:
    @classmethod
    def train(cls, rows: list[dict], u_name: str, seed: int = 0, val_rows: list[dict] | None = None,
              source: str = "unknown", use_twin: bool = True) -> "EngineModel":
        """use_twin=False: features-only forest (public datasets whose speed barely changes, e.g. CWRU)."""
        if val_rows is None:
            tr_mask, va_mask = _split(len(rows))
            val_rows = [r for r, m in zip(rows, va_mask) if m]
            rows = [r for r, m in zip(rows, tr_mask) if m]
        u, rms, temp = _col(rows, "u"), _col(rows, "rms"), _col(rows, "temp")
        m = cls()
        m.use_twin = use_twin
        m.twin = Twin.fit(u, rms, temp if np.isfinite(temp).sum() >= 30 else None) if use_twin else None
        m.u_name = u_name
        m.use_temp = m.twin is not None and m.twin.temp_coef is not None
        m.base_cols = SHAPE_COLS if use_twin else FEATURES
        F = np.stack([_col(rows, f) for f in m.base_cols], axis=1)
        m.medians = np.where(np.isfinite(F).any(axis=0), np.nanmedian(np.where(np.isfinite(F), F, np.nan), axis=0), 0.0)
        X = m._matrix(rows)
        m.anomaly = AnomalyModel().fit(X, seed=seed)
        if len(val_rows) < 10:
            raise NotEnoughData("not enough healthy validation windows to calibrate the health index")
        m.health_map = HealthMap(m.anomaly.score(m._matrix(val_rows)))
        m.meta = {"u_name": u_name, "n_rows": len(rows) + len(val_rows), "n_train": len(rows), "n_val": len(val_rows),
                  "trained_at": datetime.now(timezone.utc).isoformat(), "p_thresh": 0.5, "k": 5, "n": 8,
                  "f_level": 0.2, "source": source, "uses_temp": m.use_temp, "uses_twin": use_twin}
        return m

    def _matrix(self, rows: list[dict]) -> np.ndarray:
        F = np.stack([_col(rows, f) for f in self.base_cols], axis=1)
        F = np.where(np.isfinite(F), F, self.medians)
        if not self.use_twin:
            return F
        z_rms, z_temp = [], []
        for r in rows:
            z = self.twin.residuals(float(r["u"]), float(r["rms"]), r.get("temp") if self.use_temp else None)
            z_rms.append(z["z_rms"])
            z_temp.append(0.0 if z["z_temp"] is None else z["z_temp"])
        cols = [F, np.array(z_rms)[:, None]]
        if self.use_temp:
            cols.append(np.array(z_temp)[:, None])
        return np.hstack(cols)

    def assess(self, row: dict) -> dict:
        u, rms = row.get("u"), row.get("rms")
        if u is None or rms is None or not np.isfinite(u) or not np.isfinite(rms) or u <= 0:
            return {"state": "idle"}
        row = {**row, "u": float(u), "rms": float(rms)}
        score = float(self.anomaly.score(self._matrix([row]))[0])
        z = self.twin.residuals(row["u"], row["rms"], row.get("temp") if self.use_temp else None) if self.use_twin else {"z_rms": None, "z_temp": None}
        return {"state": "ok", "hi_raw": self.health_map.hi(score), "score": score,
                "expected": self.twin.predict(row["u"]) if self.use_twin else {"rms": None, "temp": None},
                "z_rms": z["z_rms"], "z_temp": z["z_temp"],
                "features": {f: (None if not np.isfinite(row.get(f, np.nan) if row.get(f) is not None else np.nan)
                                 else float(row[f])) for f in FEATURES}}
