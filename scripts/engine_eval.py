"""
engine_eval.py — reproducible evaluation of the unsupervised engine (FYDP O4).

    .venv\\Scripts\\python scripts\\fetch_cwru.py
    .venv\\Scripts\\python scripts\\engine_eval.py --profile 3200      # what the ADXL345-class node would see
    .venv\\Scripts\\python scripts\\engine_eval.py --profile 500       # what the rig's MPU6050 can see (500 Hz)
    .venv\\Scripts\\python scripts\\engine_eval.py --sim               # simulator ramp test (pipeline check only)

CWRU protocol (healthy-only training, split by FILE / load, never by overlapping windows):
  train      = normal baseline, loads 0 and 1 hp      (validation for the health index: normal, load 2 hp)
  test       = normal load 3 hp (label healthy) + every fault file at every load and size (label anomalous)
The CWRU motor speed barely changes with load (1797 -> 1730 rpm), so the speed-based twin has nothing to learn
there: CWRU measures the feature + Isolation Forest part only. The twin is evaluated on the simulator and the rig.
Results go to docs/eval/. Nothing is tuned on the fault files.
"""
import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "backend"), str(ROOT / "scripts")]

from engine.features import FEATURES, extract, windows        # noqa: E402
from engine.metrics import prf, roc_auc                       # noqa: E402
from engine.pipeline import EngineModel                       # noqa: E402
from fetch_cwru import FAULTS, NORMAL                         # noqa: E402

DATA = ROOT / "data" / "cwru"
OUT = ROOT / "docs" / "eval"
NOMINAL_RPM = {0: 1797.0, 1: 1772.0, 2: 1750.0, 3: 1730.0}
FS_FAULT = 12000.0                 # fault files 105-286 (drive end, 12 kHz)
FS_NORMAL = 48000.0                # healthy baseline files 97-100 were recorded at 48 kHz (about 484k samples for 10 s)
NORMAL_FILES = (97, 98, 99, 100)


def fs_source(n: int) -> float:
    return FS_NORMAL if n in NORMAL_FILES else FS_FAULT
WIN_S, HOP_S = 1.0, 0.25
SEEDS = (0, 1, 2, 3, 4)


def load_file(n: int, load: int):
    from scipy.io import loadmat
    m = loadmat(DATA / f"{n}.mat")
    de = next(k for k in m if k.endswith("_DE_time"))
    rpm_key = next((k for k in m if k.endswith("RPM")), None)
    rpm = float(np.ravel(m[rpm_key])[0]) if rpm_key else NOMINAL_RPM[load]
    return np.ravel(m[de]).astype(float), (rpm if rpm > 100 else NOMINAL_RPM[load])


def rows_for(n: int, load: int, profile: int) -> list[dict]:
    from scipy.signal import resample_poly
    x, rpm = load_file(n, load)
    fs_in = fs_source(n)
    fs = 3200.0 if profile == 3200 else 500.0
    g = int(np.gcd(int(fs_in), int(fs)))
    x = resample_poly(x, int(fs) // g, int(fs_in) // g)
    rows = []
    for w in windows(x, fs, WIN_S, HOP_S):
        r = extract(w, fs, rpm)
        r.update(u=rpm, temp=None)
        rows.append(r)
    return rows


def have(n: int) -> bool:
    return (DATA / f"{n}.mat").exists()


def run_cwru(profile: int) -> dict:
    loads = [l for l, n in enumerate(NORMAL["normal"]) if have(n)]
    if 0 not in loads or 3 not in loads:
        sys.exit("[ERROR] need normal loads 0 and 3 at least — run scripts/fetch_cwru.py")
    train_loads = [l for l in (0, 1) if l in loads]
    val_load = 2 if 2 in loads else None
    train = [r for l in train_loads for r in rows_for(NORMAL["normal"][l], l, profile)]
    val = rows_for(NORMAL["normal"][2], 2, profile) if val_load is not None else None
    test_healthy = rows_for(NORMAL["normal"][3], 3, profile)
    test_fault, tags = [], []
    for name, nums in FAULTS.items():
        for load, n in enumerate(nums):
            if have(n):
                rs = rows_for(n, load, profile)
                test_fault += rs
                tags += [name] * len(rs)
    if not test_fault:
        sys.exit("[ERROR] no fault files — run scripts/fetch_cwru.py")
    X_test = test_healthy + test_fault
    y = np.array([0] * len(test_healthy) + [1] * len(test_fault), dtype=bool)
    tags = np.array(["healthy"] * len(test_healthy) + tags)

    res = {"profile_hz": profile, "train_windows": len(train), "val_windows": len(val) if val else "block-split of train",
           "test_healthy_windows": len(test_healthy), "test_fault_windows": len(test_fault), "engine": [], "files": {
               "train_loads": train_loads, "val_load": val_load, "test_healthy_load": 3,
               "fault_files": int(sum(have(n) for ns in FAULTS.values() for n in ns))}}
    for seed in SEEDS:
        m = EngineModel.train(train, "rpm", seed=seed, val_rows=val, source="public-dataset", use_twin=False)
        a = [m.assess(r) for r in X_test]
        score = np.array([x["score"] for x in a])
        hi = np.array([x["hi_raw"] for x in a])
        flagged = hi < m.meta["p_thresh"]
        e = {"seed": seed, "auc": roc_auc(y, score), **prf(y, flagged),
             "false_alarm_rate_healthy": float(flagged[~y].mean())}
        e["recall_by_class"] = {t: float(flagged[tags == t].mean()) for t in sorted(set(tags) - {"healthy"})}
        res["engine"].append(e)

    # baseline: the existing style of rule, an RMS threshold at healthy mean + 3 sigma
    rms_tr = np.array([r["rms"] for r in train])
    thr = rms_tr.mean() + 3 * rms_tr.std()
    rms_te = np.array([r["rms"] for r in X_test])
    res["baseline_rms_3sigma"] = {"threshold_g": float(thr), "auc": roc_auc(y, rms_te), **prf(y, rms_te > thr),
                                  "false_alarm_rate_healthy": float((rms_te[~y] > thr).mean()),
                                  "recall_by_class": {t: float((rms_te[tags == t] > thr).mean()) for t in sorted(set(tags) - {"healthy"})}}
    return res


def mean_std(vals):
    v = np.array(vals, dtype=float)
    return f"{v.mean():.3f} ± {v.std():.3f}"


def markdown(res: dict) -> str:
    """ROC-AUC only. The threshold metrics (precision/recall/F1/false alarms at HI < 0.5) stay in the JSON but are not
    reported: on CWRU the healthy edge is set at 2 hp and healthy 3 hp windows sit outside it, so they would mislead."""
    E, B = res["engine"], res["baseline_rms_3sigma"]
    L = [f"# CWRU benchmark — {res['profile_hz']} Hz profile", "",
         "Public-dataset result (Case Western Reserve University bearing data, drive end; fault files 12 kHz, healthy baseline files 48 kHz, each resampled from its own rate). "
         "Features-only Isolation Forest (no twin), trained on healthy windows of loads 0-1 hp; test = healthy load 3 hp + all 36 fault files "
         "(drive end, fault sizes 0.007/0.014/0.021 in., inner race, ball, outer race at 6 o'clock, loads 0-3 hp; not the whole dataset). "
         "Not a claim about any real TwinLab machine.", "",
         f"Windows: train {res['train_windows']}, test healthy {res['test_healthy_windows']}, test fault {res['test_fault_windows']}. "
         f"Mean ± std over {len(E)} forest seeds.", "",
         "| Method | ROC-AUC |", "|---|---|",
         f"| Engine (Isolation Forest anomaly score) | {mean_std([e['auc'] for e in E])} |",
         f"| Baseline: RMS amplitude | {B['auc']:.3f} |", "",
         "Reference only (not re-run): Kolok et al. 2025, lab, one fault (imbalance), ROC-AUC 0.780.", "",
         "## Limitation: alarm threshold not reported",
         "ROC-AUC measures how well the score separates faulty from healthy windows at any threshold. A fixed alarm threshold "
         "(health index < 0.5) is **not** reported: CWRU has almost no speed variation, so there is no twin to normalise load, and "
         "the healthy edge is set on 2 hp data while the healthy test windows are 3 hp. At that threshold the engine flags a large share of the "
         "healthy 3 hp test windows (see the false_alarm_rate_healthy field per seed in the JSON; the healthy test set is one recording), so precision/recall/F1 would be misleading. Per-machine threshold calibration is needed on a real "
         "machine and is part of the live twin path, which this benchmark does not exercise.",
         "Correction 2026-12-21: the first version of this script assumed 12 kHz for every file. The healthy files (97-100) are 48 kHz, so "
         "their signal was stretched four times in time and the classes could be separated by sampling rate. Those results (0.979 and 1.000) are withdrawn "
         "(docs/eval/withdrawn-single-rate/); each file is now resampled from its own rate.", ""]
    return "\n".join(L) + "\n"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--profile", type=int, choices=(3200, 500), default=3200)
    ap.add_argument("--sim", action="store_true")
    args = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    if args.sim:
        from sim_eval import run_sim            # noqa: E402 (scripts/sim_eval.py)
        run_sim(OUT)
        return
    t0 = time.time()
    res = run_cwru(args.profile)
    (OUT / f"cwru_{args.profile}.json").write_text(json.dumps(res, indent=2))
    (OUT / f"cwru_{args.profile}.md").write_text(markdown(res), encoding="utf-8")
    print(markdown(res))
    print(f"[OK] wrote docs/eval/cwru_{args.profile}.json + .md in {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
