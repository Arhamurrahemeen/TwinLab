# Phase 27 — Twin Console (FYDP single-machine screen)

## Goal
A web screen `#/console/<device_id>` for the FYDP defence: one machine, its 3D twin with sensor pins, live measured vs the twin's expected value, and the Phase 26 engine verdict (health index, P-point, time-to-F). Shows examiners that the twin predicts the sensors. Fleet screens, alerting and push are untouched.
Spec: `docs/superpowers/specs/2026-12-21-twin-console-design.md` (approved 2026-12-21). Mockups: the "TwinLab machine console" artifact.

## Structure & steps
- `frontend/src/screens/Console.jsx` (+ css): layout, dark/light toggle, sensor tiles, engine panel, trend chart, fault strip (sim only), CWRU tab.
- `frontend/src/twin/` : loader for `assets/models-detailed/*.glb` (copied to `frontend/public/models-detailed/` by a script, not by `npm run models`), part/pin map, status tint.
- `frontend/src/App.jsx` + `nav.js`: route `#/console/<id>`; "Console" entry on machine detail and the fleet card.
- Data: existing `/devices/{id}/twin`, `/engine`, `/health`, `POST .../engine/train`; sim-control endpoint for `imbalance` / `looseness` / `bearing_wear`.
- CWRU results (`docs/eval/cwru_*.json`) copied into the frontend as a static asset.
- `DESIGN.md`: add the dark variant and the flat-console rules.
- Ordered tasks: see the plan.

## Start commands
```powershell
docker compose up -d
.venv\Scripts\python ingestion.py
.venv\Scripts\python simulator.py
cd backend; ..\.venv\Scripts\uvicorn main:app --reload --host 0.0.0.0 --port 8000
cd frontend; npm run dev        # http://localhost:5173/#/console/<device_id>
```

## Expected outcome
- Opening a simulated machine shows the model, pins, expected-vs-measured per sensor and the engine panel; injecting a fault raises sigma, tints the part, drops the health index, and shows the P-point.
- Real rig shows REAL SENSOR, no fault strip, no fuel/current claims.
- CWRU tab states 0.979 vs 0.558 RMS and the alarm-threshold limitation.
- Verified in a real browser, dark and light. No UI unit tests (project rule).
