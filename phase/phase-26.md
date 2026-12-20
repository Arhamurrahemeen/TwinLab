# Phase 26 — FYDP O3 + O4: per-asset digital twin and unsupervised engine

## Goal
Make FYDP objectives O3 (per-asset twin: expected vibration/temperature at the current operating point) and O4
(unsupervised engine: health index 0-1, P-point, time-to-F) real, on two machines: the 775 DC motor rig (MPU6050)
and one simulated NFL machine. Benchmark on CWRU. Threshold alert path and push stay untouched.
Spec: `docs/superpowers/specs/2026-12-20-fydp-twin-engine-design.md` · Plan: `docs/superpowers/plans/2026-12-20-fydp-twin-engine.md`.

## Structure & steps
- `backend/engine/` — `features.py` (window -> features), `twin.py` (expected rms/temp + residual), `forest.py` (Isolation Forest),
  `engine_health.py` (health index, P-point, time-to-F), `pipeline.py` (EngineModel), `store.py` (per-device model files).
- `backend/routers/engine.py` — `GET /devices/{id}/engine`, `GET /devices/{id}/twin`, `POST /devices/{id}/engine/train`.
- `scripts/fetch_cwru.py`, `scripts/engine_eval.py` (CWRU 3.2 kHz + 500 Hz profiles, simulator ramp), `scripts/record_baseline.py`.
- `simulator.py` + `sim-control/` — feature-level sensors and imbalance / looseness / bearing_wear injectors.
- `frontend/` — "Twin and health" panel on asset detail.
- `firmware/twinlab_rig_v1/` + `serial_bridge.py` — extra vibration features per window (build only; flashing is manual).
- Tests: `tests/engine/` (pytest). Ordered steps: see the plan (Tasks 0-11).

## Start commands
```powershell
docker compose up -d
.venv\Scripts\python ingestion.py
.venv\Scripts\python simulator.py
cd backend; ..\.venv\Scripts\uvicorn main:app --reload --host 0.0.0.0 --port 8000
cd frontend; npm run dev
.venv\Scripts\python -m pytest tests -q
.venv\Scripts\python scripts\fetch_cwru.py
.venv\Scripts\python scripts\engine_eval.py --profile 3200
```

## Expected outcome
- `pytest tests` green.
- CWRU precision/recall/F1/ROC-AUC reported for both profiles in `docs/eval/`.
- Simulated machine: train on healthy, inject imbalance -> health index falls, P-point fires, alerts/push path unchanged.
- Rig: baseline recording + twin fit works on MPU6050 data; no fault-accuracy claim without labelled fault runs.

---
## ✅ Actually achieved   <!-- 2026-12-20 — partial: see "Not done" -->

**Shipped and verified (83 pytest tests green, `.venv\Scripts\python -m pytest tests -q`):**
- `backend/engine/` — `features.py` (window -> rms/peak/crest/kurtosis/1x/2x/3x/resid; single- and 3-axis), `twin.py` (power-law vibration + quadratic temperature vs operating point, residual in healthy σ), `forest.py` (Isolation Forest), `engine_health.py` (health index, P-point k-of-n, Theil-Sen time-to-F with an honest "no clear trend"), `pipeline.py` (`EngineModel`), `store.py`, `metrics.py`.
- `backend/routers/engine.py` (in `main.py`): `GET /devices/{id}/engine`, `GET /devices/{id}/twin`, `POST /devices/{id}/engine/train`. Read-only: never creates an alert or push. Verified: untrained / no_signal / idle / ok states, same window scored once under concurrent polls (race found and fixed in self-review).
- Simulator: feature-level vibration + three ramped injectors (`imbalance`, `looseness`, `bearing_wear`), sim-control buttons, `seed_nfl.py` includes the sensors on `NFL-SITE-COMP-02`. `scripts/enable_engine_sim.py` toggles them on an existing registry.
- Web: "Twin and health" panel on machines that publish vibration + rpm/load current (renders; checked on the rig's detail page in the browser).
- Rig firmware code: `vibfeat.h` (header-only C) **compiled on the host and matched against the Python reference in 8 tests**; wired into `twinlab_rig_v1/main/main.c`; `serial_bridge.py` parses the extended line (self-test passes).
- **Simulator evaluation (SIMULATED data, pipeline check only)** `docs/eval/sim_results.md`: 0 false P-points in 50.4 h held-out healthy; imbalance P-point at 6 % severity, 3.1 h before an RMS threshold alarm; looseness and bearing wear detected (P-point at 4-7 % severity) while the RMS threshold **never** fires.

**Deviations / rulings** (full list in the plan's ledger): health index `HI = 1/(1+e²)` anchored at the healthy p95 (CDF mapping made healthy uniform on 0-1; p99 was too noisy for a small validation set); with a twin the forest sees operating-point-free columns (shape ratios + twin residuals) because raw rms/peak/a1x swing 16x with speed and diluted the fault signal (a strong 2.5x fault was only caught in ~60 % of windows before, 100 % after); CWRU runs features-only (speed barely changes with load, nothing for the twin to fit); Theil-Sen done in numpy.

**Not done / not verified (be explicit when presenting):**
- **CWRU benchmark: run 2026-12-21, 40/40 files, results in `docs/eval/cwru_3200.md` and `cwru_500.md`** (train healthy 0-1 hp, test healthy 3 hp + all 36 fault files; 5 forest seeds; the protocol was fixed before seeing results). Ranking is strong: ROC-AUC 0.979 at 3.2 kHz and 1.000 at 500 Hz, and every fault class is detected, including inner-race/ball/outer-race classes the RMS rule misses (RMS baseline ROC-AUC 0.558 at 3.2 kHz). **But the alarm operating point fails under a load change: at HI < 0.5 the engine flags 100 % (3.2 kHz) and 88 % (500 Hz) of the healthy 3 hp windows, so precision 0.89-0.91 is just "flag nearly everything" and F1 0.94-0.95 must not be quoted as a detection result.** Cause: with no twin (speed barely varies on CWRU) nothing normalises for load, and the healthy edge is set on 2 hp validation data, so 3 hp healthy looks anomalous. This does not test the twin path. Not tuned on the test files. Options for the next step: train on 0-2 hp and test on 3 hp (changes the protocol, must be stated), or report ROC-AUC only and say the threshold needs per-machine calibration. The 500 Hz baseline AUC of 0.000 means faults have *lower* low-frequency RMS than healthy 3 hp; it is not a bug in the engine.
- **Live end-to-end on the simulated machine: not verified.** The attempt was invalid because an older `simulator.py` process was still running alongside (it publishes junk on `vib_*` topics). Restart `simulator.py`, run `scripts\enable_engine_sim.py`, wait ~3 min, `scripts\record_baseline.py NFL-SITE-COMP-02 --minutes 5`, then press an injector in sim-control.
- **Rig on real hardware: not verified.** The rig works on the old firmware (MPU6050 + SHT31 OK, tach untested while spinning) and is registered on the dashboard as `TL-B49244`, but: new firmware not flashed, `main.c` changes **not compiled for ESP32** (the ESP-IDF Python env is missing on this machine; run `idf.py build` from an ESP-IDF shell), no healthy baseline recorded, no fault trials. The USB port also disappeared during the session.
- No accuracy claim on any real machine. Bearing defects cannot be seen at the rig's 500 Hz sampling; they are only benchmarked on CWRU.
- Android app untouched (web only, by design).

**Gotchas:** an old `simulator.py` still running will corrupt the demo data for any machine with feature sensors; `tests/engine/` must not have an `__init__.py` (it shadows `backend/engine`); installing scikit-learn/scipy needed hand-downloaded wheels on this network (see plan ledger).
