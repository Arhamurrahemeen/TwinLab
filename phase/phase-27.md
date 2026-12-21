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
- CWRU tab states the engine vs RMS ROC-AUC and the alarm-threshold limitation (originally 0.979 vs 0.558; those numbers were withdrawn on 2026-12-21, see phase-26; the tab reads `docs/eval/cwru_3200.json`, now 0.935 vs 0.791).
- Verified in a real browser, dark and light. No UI unit tests (project rule).

---
## ✅ Actually achieved

**Shipped** (branch `phase-27-twin-console`, frontend only, no backend change):
- `#/console/<device_id>` (`frontend/src/console/`): detailed `.glb` model per `asset_type` with orbit, pick, status-tinted parts, spin only while running, and pin labels that follow the part; sensor tiles with measured, twin-expected and sigma; engine panel (health index, 20-segment bar, P-point, time to failure labelled trend extrapolation, Train button); measured-vs-expected trend with the twin-flag and alert markers; simulator fault strip (imbalance, looseness, bearing wear, reset); CWRU benchmark tab; dark and light themes.
- Models: `assets/models-detailed/*.glb` copied to `frontend/public/models-detailed/` by `npm run console-assets` (runs before dev and build; git-ignored; never touches `npm run models` outputs).
- Entry: "Open console" on the machine detail breadcrumb row.

**Verified in a real browser** (live stack, simulated compressor `NFL-SITE-COMP-02`): injecting bearing wear took vibration from about 0 sigma to +6.4 then +11.7 sigma, tinted the compressor head red, dropped the health index from 0.64 to 0.12 (DEGRADED), reached the P-point, and the callout read "Twin flagged it. No vibration alert has fired." (that machine has no vibration threshold). Reset returned it to normal. Also checked: a `cold_storage` machine (no model, no vibration: note shown, no Train, no fault strip), the real rig `TL-B49244` offline (REAL SENSOR, NO SIGNAL, dashes, no fault strip), dark and light, the CWRU tab (0.979 / 0.780 quoted / 0.558, limitation visible). `npm run lint` shows no warnings in the new files; `npm run build` passes.

**Deviations / gotchas**
- `/health` nests the verdict under `.health`; `/engine` `p_since` is epoch seconds. Both differ from what the plan assumed.
- The lead-time line compares the twin's flag with the vibration sensor's own alert (`since_ms`), not the machine verdict: the demo compressor is DANGER from temperature for unrelated reasons.
- Compressor vibration is tinted on `part_housing` (the compressor head); `part_bearing_de` is hidden behind its motor.
- App-global `.chip` and `button` CSS leaked into the console; fixed with a `cchip` namespace and `:where(.console) button`.

**Deferred**
- Real-rig check (a spinning real machine through the console), phone layout (desktop only by design), fleet-card entry, the plant-floor screen (Phase 28), `part_fasteners` is not tinted with its parent part, the active fault is not shown as pressed after a page reload.
- Not measured: how the Alert-vs-Twin lead time looks on a machine that has a vibration threshold (needs a machine with one).
