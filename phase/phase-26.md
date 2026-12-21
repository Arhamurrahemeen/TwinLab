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
- **CWRU benchmark: run 2026-12-21, 40/40 files, results in `docs/eval/cwru_3200.md` and `cwru_500.md`** (train healthy 0-1 hp, test healthy 3 hp + all 36 fault files; 5 forest seeds; the protocol was fixed before seeing results). Reported as **ROC-AUC only**: **WITHDRAWN 2026-12-21 (sampling-rate bug):** the first run assumed 12 kHz for every file, but healthy files 97-100 are 48 kHz, so the healthy signal was stretched 4x and the forest could separate classes by sampling rate (0.979 / 1.000 / RMS 0.558 / 0.000, kept in `docs/eval/withdrawn-single-rate/`, do not quote). **Corrected (each file resampled from its own rate):** engine 0.935 ± 0.005 (3.2 kHz) and 0.904 ± 0.011 (500 Hz) vs RMS baseline 0.791 and 0.745; train 54 / calibration 37 / healthy test 37 / fault test 1332 windows. The fixed alarm threshold (HI < 0.5) is deliberately **not reported** (it flags 32-78% of the 37 healthy 3 hp windows depending on the seed: CWRU has no speed variation for a twin to normalise and the healthy edge is set at 2 hp), so no precision/recall/F1 should be quoted; the numbers stay in the JSON. Per-machine threshold calibration is needed on a real machine. Not tuned on the test files.
- **Live end-to-end on the simulated machine: verified 2026-12-21** (fresh simulator, `NFL-SITE-COMP-02`, trained on 151 healthy windows through the panel's train endpoint; chart `docs/eval/live_sim_run.html`, script `scripts/plot_live_run.py`). Healthy: 0 P-points in 30 windows (health index 0.6-0.8). Imbalance, looseness and bearing wear each drove the index to 0.12-0.17 with the P-point firing 6-8 s after the ramp started, and it recovered to ~0.65 after each was cleared. The existing threshold alert path was untouched (the only new alerts were the machine's usual temperature alerts). SIMULATED data only. **Bug found and fixed by this run:** training averaged each 2 s bucket (`fn: mean`) while live scoring uses single raw samples, so healthy live windows scored as anomalous (index 0.2-0.5, false P-point); training now samples raw values (`fn: last`, test `test_training_query_samples_raw_values_not_means`). The rig will need the same: its features are single windows too.
- **Rig on real hardware (2026-12-21): partly done, no baseline or fault trial yet.** Rig firmware with the feature code compiled for the ESP32 (first build) and flashed; crest/kurtosis computed on the board; end-to-end to the dashboard works. Findings: (1) the **tach is unusable**: the disc was solid, 4 holes were drilled (`TACH_SLOTS 4`) but the LM393 still misses most holes (rpm erratic 0-845 vs ~3,000+ rpm implied by the accelerometer; LEDs solid, threshold knob untested); dropped by decision. (2) The rig's **temperature is the SHT31 (ambient air)**, not the motor. (3) The **MPU6050 drops off the I2C bus** (3 times in ~2 h with the motor on; SHT31 on the same wires stays fine; recovers only after a USB power-cycle): likely wiring/power; the firmware's bus-reset recovery does not work. A speed-from-accelerometer diagnostic (`vibfeat_fdom`, printed as `Fdom`) is in the firmware but unreliable near Nyquist (the 500 Hz sampling sees at most 15,000 rpm). **Result: the rig runs as a fixed-speed machine.** New: a device field `engine_u` (`rpm` | `load_current` | `fixed`; unset = auto) and a fixed-speed mode in `routers/engine.py`: features-only engine, the "twin" is the healthy baseline at the trained speed (any speed change looks like a fault); `rpm` stays on the dashboard but the engine ignores it; ambient temperature is never used. The rig is set to `engine_u="fixed"` and its harmonic sensors (1x/2x/3x/resid, computed from the bad tach) are removed from its registration. The speed-dependent twin therefore exists only on the simulated machine. Still to do: healthy baseline at one fixed speed, train, and a fault trial (added mass / loosened mount).
- No accuracy claim on any real machine. Bearing defects cannot be seen at the rig's 500 Hz sampling; they are only benchmarked on CWRU.
- Android app untouched (web only, by design).

**Gotchas:** an old `simulator.py` still running will corrupt the demo data for any machine with feature sensors; `tests/engine/` must not have an `__init__.py` (it shadows `backend/engine`); installing scikit-learn/scipy needed hand-downloaded wheels on this network (see plan ledger).

**Rig baseline, 2026-12-21 (fixed speed, one steady knob setting, MPU6050 alive throughout):** trained through the panel's train endpoint (`engine_u="fixed"`, features-only). Findings: (1) the first model (147 windows, 5 min) false-alarmed on later healthy data (P-point active 32/45 polls): on a time-forward test with real rig data even a 265-row steady baseline flagged 55-83 % of later healthy windows. Cause: **slow one-directional waveform-shape drift of a healthy, warming machine**: over 18.6 min RMS moved only about +/-3 %, but peak -19 %, crest -17.5 %, kurtosis -17.6 % (accelerating late). (2) Added an optional relative `tolerance` to `EngineModel.train` (jitters healthy training/calibration rows; used only for fixed-speed models, `FIXED_TOLERANCE = 0.05`): on held-out real rig data false alarms 66.7 % -> 0 %, and synthetic faults built from the real rows (+30 % rms/+10 % crest; +50 %/+30 %) were still flagged 100 % (not a real fault trial). (3) But 5 % cannot cover the long-run drift: the index slid 0.89 -> 0.25 over 40 s on a 12-min baseline. Retraining on the latest 5 min restores it (index 1.00). **Consequence: the rig's full health index needs a baseline recorded shortly before use (or an adaptive baseline); the RMS-only z-score (`z_rms`) is stable and is the more reliable real-hardware signal.** No real fault trial yet.
