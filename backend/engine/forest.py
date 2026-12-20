"""Isolation Forest wrapper: standardise, fit on healthy windows only, score = how anomalous (higher = worse)."""

import numpy as np
from sklearn.ensemble import IsolationForest

SD_FLOOR = 1e-9


class AnomalyModel:
    def fit(self, X: np.ndarray, seed: int = 0) -> "AnomalyModel":
        X = np.asarray(X, dtype=float)
        self.mu = X.mean(axis=0)
        self.sd = np.maximum(X.std(axis=0), SD_FLOOR)
        self.forest = IsolationForest(n_estimators=200, contamination="auto", random_state=seed)
        self.forest.fit((X - self.mu) / self.sd)
        return self

    def score(self, X: np.ndarray) -> np.ndarray:
        X = np.atleast_2d(np.asarray(X, dtype=float))
        return -self.forest.score_samples((X - self.mu) / self.sd)
