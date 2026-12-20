# FYDP Twin + Unsupervised Engine Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Per-asset digital twin (O3) and Isolation-Forest health engine (O4) running on a simulated NFL machine and the MPU6050 rig, benchmarked on CWRU.

**Architecture:** A pure-numpy feature layer feeds a per-asset twin (expected rms/temp from the operating point) and an Isolation Forest trained on healthy windows only. Health index, P-point and time-to-F sit on top. A separate `backend/engine/` package + `routers/engine.py`; the threshold alert path is untouched.

**Tech Stack:** Python 3.12 `.venv`, numpy, scipy, scikit-learn, joblib, pytest; FastAPI/Motor/InfluxDB (existing); React (web panel); ESP-IDF C (rig firmware).

**Spec:** `docs/superpowers/specs/2026-12-20-fydp-twin-engine-design.md`

## Global Constraints

- MQTT topic contract unchanged: `twinlab/device/{device_id}/sensor/{name}`, payload `{"value","unit","ts"(ms)}`.
- Do not touch `backend/health.py` verdict, `alerts.py`, FCM push. Engine never triggers push.
- Validate ids with `^[\w\-]+$`; log-and-continue (no crash on bad payload); heavy compute via `run_blocking` / executor, never on the event loop.
- Healthy-only training; train/test split by file or load condition, never by overlapping windows.
- Rig claims limited to imbalance/looseness; bearing results from CWRU only; simulator output labelled SIMULATED, never an accuracy claim.
- Model storage: `backend/engine_models/{device_id}.joblib` (gitignored). CWRU data: `data/cwru/` (gitignored).
- Defaults (my calls, in spec): IF `n_estimators=200, random_state=0`; P-point = HI < 0.5 in 5 of last 8 windows; F = HI 0.2; harmonic bin tolerance ±2 bins.
- Commit only when the user asks (CLAUDE.md); steps below say "checkpoint" = run tests, no git commit.

## Review Focus

1. Constant/zero-amplitude window (stopped machine): no NaN/inf/crash from kurtosis, crest, FFT (test in Task 1).
2. rpm missing or 0: harmonic features NaN, engine reports `idle`, not a score (Tasks 1, 4, 6).
3. Too few healthy rows or one operating point: `NotEnoughData`, no fake model (Tasks 2, 4).
4. Live payload missing a feature or temperature sensor: imputed from training medians, no crash (Task 4, 6).
5. Stale/NO SIGNAL device: endpoint returns `no_signal`, never an old health index (Task 6).

---

### Task 0: Setup, phase file, deps

**Files:** Create `phase/phase-26.md`, `tests/conftest.py`, `tests/engine/__init__.py`; Modify `requirements.txt`, `.gitignore`, `CLAUDE.md`

- [ ] Write `phase/phase-26.md` per CLAUDE.md §7 template (Goal, Structure & steps, Start commands, Expected outcome) from the spec.
- [ ] `.venv\Scripts\python -m pip install scikit-learn scipy joblib pytest`; add `scikit-learn`, `scipy`, `joblib`, `pytest` to `requirements.txt`.
- [ ] `tests/conftest.py` inserts `backend/` and repo root into `sys.path`.
- [ ] `.gitignore`: add `data/cwru/`, `backend/engine_models/`.
- [ ] `CLAUDE.md`: Isolation Forest allowed inside `backend/engine/` only; engine unit tests allowed; Phase 26 row in §8.
- [ ] Verify: `.venv\Scripts\python -m pytest tests -q` runs (0 tests, exit 5 is fine).

### Task 1: Feature layer

**Files:** Create `backend/engine/__init__.py`, `backend/engine/features.py`, `tests/engine/test_features.py`

**Produces:**
```python
FEATURES = ["rms","peak","crest","kurtosis","a1x","a2x","a3x","resid_frac"]
FEATURE_SENSORS = {"vibration":"rms","vib_peak":"peak","vib_crest":"crest","vib_kurtosis":"kurtosis",
                   "vib_1x":"a1x","vib_2x":"a2x","vib_3x":"a3x","vib_resid":"resid_frac"}
def extract(x: np.ndarray, fs: float, rpm: float | None = None) -> dict[str, float]
def windows(x: np.ndarray, fs: float, win_s: float, hop_s: float | None = None) -> Iterator[np.ndarray]
```

- [ ] Tests: `test_pure_sine_rms_and_crest` (1 g amp sine → rms≈0.707, crest≈1.414, kurtosis≈1.5); `test_harmonic_amplitude_at_1x` (sine at rpm/60 Hz → `a1x`≈amp, `a2x`≈0); `test_dc_offset_removed`; `test_no_rpm_gives_nan_harmonics`; `test_zero_window_is_finite` (all zeros → rms 0, crest 0, kurtosis 0, resid_frac 0, no NaN); `test_harmonic_above_nyquist_is_nan`; `test_windows_count`.
- [ ] Run → FAIL. Implement: subtract mean, rms, peak = max|x|, crest = peak/rms (0 if rms 0), kurtosis = non-excess 4th moment ratio (0 if variance 0), `aNx` = amplitude of Hann-windowed rFFT around N·rpm/60 (±2 bins, peak amplitude corrected to sine amplitude), NaN if rpm falsy or harmonic > 0.95·fs/2; `resid_frac` = 1 − (energy in the 1x–3x bands)/total energy, 0 if no energy (NaN if rpm missing).
- [ ] Run → PASS (checkpoint).

### Task 2: Twin

**Files:** Create `backend/engine/twin.py`, `tests/engine/test_twin.py`

**Produces:**
```python
class NotEnoughData(Exception): ...
class Twin:
    @classmethod
    def fit(cls, u: np.ndarray, rms: np.ndarray, temp: np.ndarray | None = None, min_rows: int = 30) -> "Twin"
    def predict(self, u: float) -> dict   # {"rms": float, "temp": float | None}
    def residuals(self, u: float, rms: float, temp: float | None) -> dict  # {"z_rms": float, "z_temp": float | None}
    def to_dict(self) -> dict;  @classmethod from_dict(cls, d: dict) -> "Twin"
```

- [ ] Tests: `test_recovers_power_law` (rms = 0.002·u² + noise → predict within 5 % at held-out u); `test_residual_is_zero_mean_on_healthy`; `test_fault_gives_large_z` (rms ×3 → z_rms > 5); `test_temp_quadratic_fit`; `test_raises_below_min_rows`; `test_raises_single_operating_point` (u spread < 5 % of mean → `NotEnoughData`); `test_roundtrip_dict`.
- [ ] Implement: rms via log-log least squares (`rms_exp = a·u^b`, u,rms must be >0, drop others); temp via ridge-regularised quadratic in u; `sigma` = std of healthy residuals (rms residual in log space, floored at 1e-6; temp floored at 0.1 °C); `z_rms` = log(rms/rms_exp)/sigma.
- [ ] Run → PASS (checkpoint).

### Task 3: Anomaly model, health index, tracker

**Files:** Create `backend/engine/forest.py`, `backend/engine/engine_health.py`, `tests/engine/test_forest_health.py`

**Produces:**
```python
class AnomalyModel:
    def fit(self, X: np.ndarray, seed: int = 0) -> "AnomalyModel"   # standardises, IsolationForest(n_estimators=200)
    def score(self, X: np.ndarray) -> np.ndarray                    # higher = more anomalous
class HealthMap:
    def __init__(self, val_scores: np.ndarray)
    def hi(self, score: float) -> float                             # 1.0 typical healthy .. 0.0 beyond all healthy
class Tracker:
    def __init__(self, p_thresh=0.5, k=5, n=8, f_level=0.2, trend_window=60, ema=0.3)
    def update(self, ts_s: float, hi: float) -> dict  # {"hi","p_point":bool,"p_since":ts|None,"ttf_h":float|None,"ttf_reason":str|None}
```

- [ ] Tests: `test_anomaly_scores_outliers_higher` (gaussian blob; far points score higher, AUC>0.95); `test_healthmap_bounds` (healthy median → ≥0.5, extreme score → 0.0, monotone non-increasing); `test_tracker_no_p_on_healthy_noise` (500 healthy HIs → no p_point); `test_tracker_p_point_on_drop` (HI falls to 0.3 → p_point True within n windows); `test_ttf_linear_decline` (HI declining 0.6→0.4 over 2 h → ttf ≈ time to 0.2 within 25 %); `test_ttf_none_when_flat` (reason `"no clear degradation trend"`); `test_ttf_none_before_p`.
- [ ] Implement: HealthMap = 1 − empirical CDF position of score among validation healthy scores, clipped; Tracker EMA-smooths HI, p_point on k-of-n rule, Theil-Sen (scipy `theilslopes`) over last `trend_window` samples after P, slope must be < 0 with upper CI bound < 0 else null with the reason.
- [ ] Run → PASS (checkpoint).

### Task 4: Pipeline (twin + forest + health) and store

**Files:** Create `backend/engine/pipeline.py`, `backend/engine/store.py`, `tests/engine/test_pipeline.py`

**Consumes:** Tasks 1-3. **Produces:**
```python
ROW_KEYS = FEATURES + ["u", "temp"]          # one training/scoring row is a dict
class EngineModel:
    @classmethod
    def train(cls, rows: list[dict], u_name: str, seed: int = 0) -> "EngineModel"  # raises NotEnoughData
    def assess(self, row: dict) -> dict   # {"state":"ok"|"idle","hi_raw","score","expected":{rms,temp},"z_rms","z_temp","features":{...}}
    meta: dict                            # u_name, n_rows, trained_at, p_thresh, f_level, source
def save(model: EngineModel, device_id: str) -> None
def load(device_id: str) -> EngineModel | None
```

- [ ] Tests: `test_train_and_score_healthy_vs_fault` (synthetic rows over a u range; healthy hold-out hi_raw median > 0.4; imbalance-style rows (rms×2.5, a1x×3) hi_raw < 0.1); `test_missing_feature_is_imputed`; `test_missing_temp_ok_when_trained_without_temp`; `test_idle_when_u_missing_or_zero` (state `"idle"`, no score); `test_train_too_few_rows_raises`; `test_save_load_roundtrip` (tmp dir via monkeypatch of the store directory; same assess output); `test_load_missing_returns_none`; `test_bad_device_id_rejected` (store raises `ValueError` on `"../x"`).
- [ ] Implement: 70/30 train/validation split by contiguous blocks (not random windows); X = standardised FEATURES (NaN imputed with training medians) + `z_rms` (+ `z_temp` if trained with temp); validation scores → HealthMap; joblib dump.
- [ ] Run → PASS (checkpoint).

### Task 5: CWRU fetch + evaluation

**Files:** Create `scripts/fetch_cwru.py`, `scripts/engine_eval.py`, `tests/engine/test_eval_smoke.py`; Output `docs/eval/cwru_results.json`, `docs/eval/cwru_results.md`

- [ ] `fetch_cwru.py`: download the CWRU 12 kHz drive-end set (normal 0-3 hp; inner race, ball, outer race @6 o'clock, 0.007/0.014/0.021 in, 0 hp) from the CWRU bearing data centre into `data/cwru/`, skip files present with plausible size, print `[OK]`/`[ERROR]` per file, exit non-zero if the normal files are missing. Record the exact file list in the script.
- [ ] `engine_eval.py` (`--profile 3200|500`): load `.mat` DE signals, `scipy.signal.resample_poly` to profile rate (3200: up 4 down 15; 500: low-pass 184 Hz then resample), window 0.5 s hop 0.25 s, rpm from file; train on normal 0-1 hp windows, validate on normal 2 hp, test on normal 3 hp + all faults (labels: fault=1). Operating point `u` = rpm; no temperature. Metrics: precision, recall, F1, ROC-AUC at the P-threshold HI<0.5 and ROC-AUC on raw score; baselines: rms-only z-score threshold (3σ of healthy rms) and a "twin-less" forest (features only). Write JSON + a markdown table.
- [ ] `test_eval_smoke.py`: run the metric helper on synthetic scores (`test_metrics_perfect_separation`, `test_metrics_no_leakage_split` asserting train and test file sets are disjoint).
- [ ] Run fetch, then `engine_eval.py --profile 3200` and `--profile 500`; record real numbers. If a number is bad, report it; do not tune on test faults.

### Task 6: Backend integration

**Files:** Create `backend/routers/engine.py`; Modify `backend/main.py` (include router), `backend/db/influx.py` only if a helper is needed; Create `tests/engine/test_engine_router.py`

**Consumes:** `EngineModel`, `store`, `features.FEATURE_SENSORS`, `health.last_known`, `health.STALE_S`. **Produces:**
```
GET  /devices/{id}/engine  -> {"state": "untrained"|"idle"|"no_signal"|"ok", "hi","p_point","p_since","ttf_h","ttf_reason","features","meta","source"}
GET  /devices/{id}/twin    -> {"state", "u_name","u","expected":{rms,temp},"measured":{rms,temp},"z_rms","z_temp","history":[{ts,expected,measured}]}
POST /devices/{id}/engine/train?minutes=30  -> {"state":"trained"|"not_enough_data","n_rows",...}   (rows from InfluxDB, pivoted per ts)
def row_from_last_known(readings: dict, u_name: str) -> dict
```

- [ ] Tests (FastAPI TestClient with monkeypatched `last_known`, store dir, device lookup): `test_bad_id_400`; `test_untrained`; `test_no_signal_when_stale` (last rx older than `STALE_S`); `test_idle_when_not_running`; `test_ok_returns_hi`; `test_row_from_last_known_missing_temp`; `test_train_not_enough_data_returns_state_not_500`.
- [ ] Implement per-device `Tracker` kept in memory; scoring in `run_blocking`; `u_name` = `rpm` if the device publishes `rpm` else `load_current`; `source` = `real` | `simulated` from device registry `source`. Wire into `main.py`.
- [ ] Run → PASS (checkpoint); manual `curl` against a running stack in Task 9.

### Task 7: Simulator fault generation + sim-control

**Files:** Modify `simulator.py`, `seed_nfl.py` (add feature sensors + `vib_*` to the chosen NFL machine's `sensors`), `sim-control/src/*` (three buttons + ramp seconds); Create `tests/test_sim_features.py` (the repo's existing flat style stays for old scripts)

- [ ] Tests: `test_healthy_features_follow_load` (rms rises with load_current per the sim's power law within noise); `test_imbalance_ramp_raises_rms_and_a1x`; `test_looseness_raises_a2x_a3x_kurtosis`; `test_bearing_wear_raises_kurtosis_crest_resid`; `test_ramp_is_monotonic_and_capped`.
- [ ] Implement in `simulator.py` a helper `_feature_values(device_id, base, ctrl, t, load) -> dict` publishing `vib_peak, vib_crest, vib_kurtosis, vib_1x, vib_2x, vib_3x, vib_resid` plus a load-dependent `vibration` for the one chosen machine; new injectors `imbalance`, `looseness`, `bearing_wear` read from `ctrl["inject"][name]` with `since` + `ramp_s`; existing injectors and `fuel_theft` etc. untouched.
- [ ] sim-control: three buttons wired to the existing inject API.
- [ ] Run tests → PASS (checkpoint). End-to-end check in Task 9.

### Task 8: Simulator evaluation + lead time

**Files:** Modify `scripts/engine_eval.py` (`--sim` mode); Output `docs/eval/sim_results.md`

- [ ] Generate a long healthy run (≥ 24 h simulated at 1 window/min) + an imbalance ramp through the simulator's feature function (no MQTT needed); train on the healthy run's first 70 %; report false alarms/week on the rest, P-point lead time vs the first alarm of a vibration threshold at the existing placeholder limit.
- [ ] Header of the output states SIMULATED; no accuracy claim.

### Task 9: Web panel + live end-to-end

**Files:** Modify `frontend/src/` asset detail page; create `frontend/src/components/TwinHealth.jsx` (+ any api helper beside existing fetch helpers); follow `DESIGN.md` tokens.

- [ ] Panel: health index gauge (value + word, not colour only), expected-vs-measured mini chart for vibration and temperature, residual chips, P-point line, time-to-F text or `ttf_reason`, source badge (REAL RIG / SIMULATED), "Train on last 30 min" button, `untrained`/`idle`/`no_signal` states.
- [ ] Live check with the stack up (`docker compose up -d`, ingestion, simulator, backend, frontend): train on healthy sim data, press `imbalance`, watch HI drop and P-point fire; confirm Alerts/push path unchanged (no new alerts created by the engine).
- [ ] Capture result in `phase/phase-26.md`.

### Task 10: Rig firmware, bridge, baseline recording

**Files:** Modify `firmware/twinlab_rig_v1/main/main.c`, `serial_bridge.py`; Create `scripts/record_baseline.py`

- [ ] Firmware: from the existing 512-sample window compute peak, crest, kurtosis, and Goertzel amplitudes at 1x/2x/3x of tach rpm (skip when rpm < 60 or harmonic ≥ 0.95·250 Hz), `vib_resid`; publish as `vib_peak, vib_crest, vib_kurtosis, vib_1x, vib_2x, vib_3x, vib_resid`; extend the serial line with them. Flat C, no new components. Build with `idf.py build` only; flashing is the user's step.
- [ ] `serial_bridge.py`: extend `FIELDS`/`selftest` for the new line format (keep old-format lines parsing).
- [ ] Offline cross-check: `tests/engine/test_firmware_port.py` implements the same Goertzel math in numpy and asserts it matches `features.extract` on a synthetic window within 2 %.
- [ ] `record_baseline.py`: query InfluxDB for a device and time range, write rows CSV, and optionally POST train; prints the run guide (speeds to cover).

### Task 11: Docs and wrap-up

**Files:** Modify `phase/phase-26.md` (Actually achieved), `CLAUDE.md` §8 row, `docs/eval/*`; update vault `FYP_TwinLab/00_Admin/FYP_Info.md` build-progress.

- [ ] Run full `pytest tests -q` and the evaluation scripts; paste real numbers into `phase/phase-26.md`; state what is simulated/real and what was not done.
- [ ] Update the vault build-progress bullets and open items honestly.

---

## Self-review notes
- Spec coverage: features (T1), twin (T2), engine/HI/P/TTF (T3-4), CWRU + sim evaluation (T5, T8), backend endpoints (T6), simulator/sim-control (T7), web panel (T9), rig firmware/bridge/baseline (T10), docs (T11), CLAUDE.md edits (T0, T11).
- Types: `row` keys = `ROW_KEYS` used in T4 and T6; `FEATURE_SENSORS` defined once in T1 and used in T6/T7/T10.

---

## Execution ledger (rulings made while building)

- **Ruling: health index** — spec said "empirical CDF of the anomaly score"; that makes healthy windows uniform on 0..1, so ~half would look unhealthy. Used `HI = 1/(1+e²)`, `e = (score − healthy median)/(healthy p99 − median)`: typical healthy ≈ 1.0, edge of healthy = 0.5. Cost if wrong: HI thresholds (0.5 P-point, 0.2 F) shift meaning; calibrated per asset on healthy validation data, so low.
- **Ruling: Theil-Sen in numpy** (not `scipy.stats.theilslopes`) — no CI from scipy; instead require median slope < 0 and ≥ 80 % of pairwise slopes negative. Keeps scipy out of the live backend (only the eval scripts need it).
- **Ruling: train/val split** — block-interleaved (every 4th block of 20 windows is validation) instead of a contiguous 70/30, so both halves cover the whole speed/load range.
- **Ruling: features have a 3-axis form** (`extract_xyz`) because the rig's MPU6050 gives 3 axes; single-axis `extract` is a wrapper (tested equal). Total power via Parseval so the firmware needs no full FFT.
- **Ruling: CWRU runs features-only (`use_twin=False`)** — CWRU speed varies 1.4 % across loads, the twin's operating-point regression has nothing to fit there. The twin is evaluated on the simulator and rig.
- **Ruling: `tests/engine/` has no `__init__.py`** — otherwise the test package shadows `backend/engine`.
- **Ruling: router not included in `main.py` until scikit-learn is installed** — the user's backend runs with `--reload`; importing sklearn before it exists would crash it.
- **Ruling: rig firmware (`twinlab_rig_v1`) gets the features, not `twinlab_node_v1`** — CLAUDE.md's "don't expand the node's sensor set" is about the node.
- **Ruling: `pub_reading` payload precision `%.3f` → `%.5f`** — harmonic amplitudes of a few mg need more digits.
- **Not verified:** `main.c` changes are not compiled for ESP32 (the ESP-IDF Python env is missing on this machine). The feature code itself (`vibfeat.h`) is compiled on the host and matches the Python reference (8 tests).
- **Process note:** installs were blocked for hours by a slow, drop-prone connection to files.pythonhosted.org (~10 kB/s).
