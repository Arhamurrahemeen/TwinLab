"""Per-device model files: backend/engine_models/{device_id}.joblib (gitignored)."""

import re
from pathlib import Path

import joblib

MODEL_DIR = Path(__file__).resolve().parent.parent / "engine_models"
_SAFE_ID = re.compile(r"^[\w\-]+$")


def _path(device_id: str) -> Path:
    if not _SAFE_ID.match(device_id or ""):
        raise ValueError(f"bad device id {device_id!r}")
    return MODEL_DIR / f"{device_id}.joblib"


def save(model, device_id: str) -> None:
    p = _path(device_id)
    p.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(model, p)


def load(device_id: str):
    p = _path(device_id)
    return joblib.load(p) if p.exists() else None
