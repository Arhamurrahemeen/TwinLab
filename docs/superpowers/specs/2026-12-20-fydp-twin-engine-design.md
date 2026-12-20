# FYDP O3 + O4: per-asset digital twin and unsupervised engine — design

Date: 2026-12-20 · Status: **draft, awaiting approval** · Phase file: `phase/phase-26.md` (created at plan time)

## Intent and why

FYDP objectives O3 (per-asset digital twin that gives expected vibration and temperature at the current operating point) and O4 (unsupervised engine: health index 0-1, P-point detection, time-to-F estimate) are the two main technical contributions the panel accepted on 2026-10-28 and has not yet seen working. Today TwinLab only has threshold rules (`backend/health.py`) and a linear extrapolation (`backend/routers/rul.py`). The existing 3D twin is visual only. Goal: both objectives working end to end on **two machines** (the 775 DC motor rig with MPU6050, and one simulated NFL machine), with measured, honestly labelled evaluation numbers.

## Goals

1. **Feature layer** — one function turns a window of acceleration into a sample-rate-agnostic feature vector (RMS, peak, crest factor, kurtosis, 1x / 2x / 3x amplitude at running speed, residual-energy fraction). Used identically for CWRU, simulator and rig.
2. **Twin (O3)** — per asset, fitted from healthy data only: expected vibration RMS and temperature as a function of the operating point (rpm, else load current). Output: expected value, measured value, residual normalised by the healthy residual spread.
3. **Engine (O4)** — Isolation Forest on [feature vector + twin residuals], trained on healthy windows only. Output per asset: health index 0-1, P-point flag (first sustained drop), time-to-F estimate with honest "not enough trend" state.
4. **Evaluation** — reproducible script producing precision, recall, F1, ROC-AUC, false alarms per week and lead time vs the existing threshold engine; CWRU benchmark (3.2 kHz profile and a 500 Hz "what the MPU6050 can see" profile); simulator ramp test.
5. **Live integration** — new backend endpoints, simulator fault injectors, a twin/engine panel on the web asset detail page, rig firmware + serial bridge publishing the extra features.
6. **Reliable** — engine modules unit-tested; heavy work off the event loop; log-and-continue.

## Non-goals / anti-goals

- No changes to the threshold alert path, `health.py` verdict, or FCM push. Engine output never triggers a push in this phase.
- Android app screens: out of scope (Android keeps showing the existing verdict). Web only.
- No LSTM, no trained RUL. Time-to-F is trend extrapolation and is labelled as such.
- No accuracy claim on the real rig (no labelled faults yet) and no bearing-defect claim from the MPU6050 rig (500 Hz sampling cannot see the bearing band). Bearing results come from CWRU only, labelled as public-dataset results.
- Simulator results validate the pipeline, never accuracy. UI keeps the SIMULATED badge.
- Anti-goal: a result that looks good because training and test windows overlap or because test faults leak into training. Healthy-only training, split by file/load condition, is a hard rule.

## Constraints

- Python 3.12 `.venv`; add `scikit-learn`, `scipy`, `joblib` to `requirements.txt`. Backend rules in `CLAUDE.md` §5: flat/simple, `pydantic-settings`, async Motor, validate IDs `^[\w\-]+$`, log-and-continue, blocking compute via `run_blocking`/executor (Phase 22 lesson).
- MQTT topic contract unchanged: new features are just new sensor names under `twinlab/device/{id}/sensor/{name}`.
- Rig firmware is ESP-IDF, flat C (`firmware/twinlab_rig_v1/main/main.c`): 512 samples at 500 Hz, MPU6050 low-pass 184 Hz, tach for rpm. Flashing is done by the user.
- `CLAUDE.md` currently says Isolation Forest is parked and "don't write a test suite". Both are updated as part of this work (Isolation Forest allowed in `backend/engine/` only; unit tests allowed for the engine).

## Approaches considered

- **A. Shared feature layer + twin residual + Isolation Forest (chosen).** One feature function across public data, simulator and rig; enables benchmarking and live use. Cost: simulator must model faults at feature level; rig firmware must publish extra features.
- B. Scalar-only engine on existing 1 Hz vibration/temperature/current. Works today but cannot be benchmarked on public data and is weak for fault types. Rejected.
- C. Offline notebook only. Rejected: panel and objectives need a working twin; user chose backend integration.

## Design

### Layout
```
backend/engine/
  features.py      window -> feature dict (pure numpy)
  twin.py          fit/predict expected rms+temp from operating point; residuals
  forest.py        IsolationForest wrapper: fit(healthy), score(window)
  engine_health.py score -> HI 0-1, P-point rule, time-to-F
  store.py         save/load model per device (backend/engine_models/{id}.joblib + json meta)
backend/routers/engine.py   GET /devices/{id}/twin, GET /devices/{id}/engine, POST /devices/{id}/engine/train
scripts/engine_eval.py      CWRU + simulator evaluation, writes docs/eval/*.json + .md
scripts/fetch_cwru.py       downloads the CWRU .mat files into data/cwru (gitignored)
scripts/record_baseline.py  pulls a time range of features from InfluxDB -> training
```

### Features (`features.py`)
Input: acceleration samples `x` (g, gravity removed), sample rate `fs`, running speed `rpm` (optional). Output: `rms, peak, crest, kurtosis, a1x, a2x, a3x, resid_frac` where `aNx` is the spectral amplitude at N x f_run (Goertzel / FFT bin interpolation, +-2 bins), `resid_frac` = energy not in the first three harmonics / total. Without rpm the harmonic features are NaN and imputed by training median (documented). Same function is the reference for the firmware port (O2 check: firmware values match offline within tolerance).

### Twin (`twin.py`)
Operating point `u` = rpm if the asset publishes it, else load_current. Fitted on healthy windows:
- `rms_exp = a * u^b` (log-log least squares; physical prior: imbalance force ~ speed^2).
- `temp_exp = c0 + c1*u + c2*u^2` ridge-regularised, plus ambient term when an ambient sensor exists.
- Residual `z = (measured - expected) / sigma_healthy` (sigma from healthy residuals, floor to avoid div by zero).
- Refuses to fit with fewer than N healthy windows or a degenerate operating range (returns "not enough healthy data" state rather than a fake model).

### Engine (`forest.py`, `engine_health.py`)
- Feature vector = features + `z_rms` + `z_temp`, standardised with healthy mean/std.
- `IsolationForest(n_estimators=200, contamination="auto", random_state=0)`, fit on healthy only.
- Health index: empirical CDF of the anomaly score against a held-out healthy validation split, mapped so 1.0 = typical healthy, 0.0 = beyond all healthy; EMA-smoothed over windows.
- P-point: HI below `P_THRESH` for `k` of the last `n` windows (defaults 0.5, 5 of 8, tuned on healthy validation for a target false-alarm rate, stored in model meta).
- Time to F: Theil-Sen slope of HI over the last M windows after P; if slope not significantly negative, report `null` with reason `"no clear degradation trend"`; otherwise extrapolate to F = `HI 0.2` (rig-specific definition of F is an open FYP item; stored in meta and shown in the UI).

### Backend integration
- `main.py` MQTT bridge keeps `last_known`; a small per-device window buffer collects feature sensors; engine scoring runs in an executor, result cached per device (never blocks the event loop). Endpoints return JSON; if no model exists they return `{"state": "untrained"}`.
- Models saved per device; `POST .../engine/train?from=&to=` trains on a healthy time range pulled from InfluxDB.

### Simulator and sim-control
`simulator.py` gains, for assets with a vibration sensor, feature-level generation (healthy baseline + noise) and three ramped injectors: `imbalance` (a1x and rms up with a ramp), `looseness` (a2x/a3x and kurtosis up), `bearing_wear` (kurtosis, crest, resid_frac up). The existing injectors and the scalar `vibration` sensor are unchanged. `sim-control` gets three buttons + ramp-time field.

### Rig
`twinlab_rig_v1/main.c` additionally publishes `vib_peak, vib_crest, vib_kurtosis, vib_1x, vib_2x, vib_3x, vib_resid` per window (computed from the same 512 samples already captured, using tach rpm). `serial_bridge.py` parses the extended line. Healthy baseline recording and, when the user can, imbalance (added mass) and looseness (loosened mount) runs are labelled by time range.

### Web UI
Asset detail gains a "Twin and health" panel: health index gauge, expected-vs-measured chart for vibration and temperature, residual chips, P-point status, time-to-F text (or the reason there is none), and a data-source badge (REAL RIG / SIMULATED / PUBLIC DATASET).

### Evaluation (`scripts/engine_eval.py`)
- CWRU: healthy = normal baseline files (train on loads 0-1 hp, validate on 2 hp healthy); test = all fault files (inner race, ball, outer race, 3 sizes). 12 kHz drive-end data resampled to 3.2 kHz (`resample_poly` 4/15); second profile resampled to 500 Hz with 184 Hz low-pass to show what the rig can see. Metrics: precision, recall, F1, ROC-AUC; baselines = RMS threshold (our current rule type) and Kolok et al. 2025 reference (F1 0.715, quoted only, not re-run).
- Simulator: imbalance ramp; lead time of P-point vs threshold alarm; false alarms per week on a long healthy run.
- Rig: healthy-baseline false-alarm rate always; fault results only if real fault runs are recorded.
- Output tables written to `docs/eval/` for the report and slides.

## Left to the builder (my calls, marked)
- Exact feature constants (harmonic bin tolerance, window length), P-point defaults, model file locations. (My calls; tuned only on healthy validation data.)
- NASA IMS / Paderborn lead-time benchmark: stretch, only after CWRU is done.

## Risks
- CWRU download or format surprises (mitigation: `fetch_cwru.py` checks file sizes, skips cleanly).
- MPU6050 noise floor / 184 Hz low-pass may make imbalance on a small 775 motor hard to separate; evaluation reports what is measured, nothing more.
- Firmware change needs flashing by the user; backend and simulator work do not depend on it.
