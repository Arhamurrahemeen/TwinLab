# Twin Console — design

Date: 2026-12-21. Status: **approved 2026-12-21** (user, after viewing the mockups). Updated: models load from `assets/models-detailed/*.glb`; look is the flat dark/light console. Branch context: `phase-26-twin-engine`.

## Intent
A new web screen for the FYDP defence: one machine at a time, an engineering-console view (Ansys-like in feel, not in physics). The 3D twin sits in the centre with its live sensor readings pinned to the parts that carry them. The screen's job is to show professors that the twin predicts the sensors: expected vs measured, and the engine's verdict on the gap.
Audience: technical operator and examiners, on a laptop or projector. Not the owner (the owner uses the Android app) and not the fleet overview (unchanged).

## Goals
- Open any machine that has vibration data and see, on one screen: the 3D twin, every sensor's live value, the twin's expected value beside it, the deviation in sigma, the engine health index, P-point and time-to-failure (labelled a trend extrapolation).
- Work identically for a simulated machine and the real ESP32 rig (MQTT contract is source-agnostic). A badge says REAL SENSOR or SIMULATED, taken from the device `source` field.
- For simulated machines, a fault-injection strip (imbalance, looseness, bearing wear) so the examiner sees the twin react live.
- A CWRU tab with the recorded benchmark as independent validation, stated honestly.
- "Motor" and "Generator" both selectable, plus pump, compressor and chiller, from the detailed `.glb` models in `assets/models-detailed/` (OpenCAD + Blender, committed 40421d9).

## Non-goals
- No Android version.
- No colour-contour or heat field across the body. We have point sensors and no solver; a smooth field would be invented.
- No change to alerting. This screen is read-only apart from the existing train and simulator-injection actions. Nothing here creates an alert or a push.
- No new backend endpoints unless a gap is found (see Builder notes). No new dependencies.

## Anti-goals (a failure even if it works)
- Anything that implies physics we don't compute (FEA, fields, "stress").
- Hiding the CWRU limitation. The alarm threshold fails under load shift; the tab must say so next to the strong ROC-AUC (0.979 vs 0.558 RMS baseline at 3200 Hz).
- Claiming fuel-theft or overload works on real hardware (project rule).

## Look (approved on the mockup artifacts)
- Flat, not glassy: static grid background (160 px + 32 px), square corners, solid panels with 1 px hairlines, no blur, glow or shadow.
- **Dark and light both**, toggle in the header, initial from `prefers-color-scheme`. Brighter status colours than the Shade Card: DANGER solid bright red (throbs), CHECK amber hatch, OK outlined green, NO SIGNAL dotted grey; every status is word + icon + pattern.
- Less text: sensors as four tiles (icon, big value, sigma, "twin x"), engine as health index + segment bar + P-point + time to failure, one callout line ("Twin flagged it N s before the alert") only once a fault is caught.
- This differs from `DESIGN.md` (light Shade Card). `DESIGN.md` gets a dark variant section as part of this phase; the fleet screens stay as they are.

## Screen
Route `#/console/<device_id>`, entered from a "Console" button on the machine detail screen and from the fleet card. Sketch:

```
+--------------------------------------------------------------------------+
| <- Fleet   TL-B49244  Motor   [REAL SENSOR]            Health 0.82 HEALTHY|
+--------------+---------------------------------------+-------------------+
| SENSORS      |            3D TWIN (orbit)            | ENGINE            |
| vibration    |        o vib 0.21 g (exp 0.20)        | Health index  0.82|
|  0.21 / 0.20 |   [ motor ]=====[ pump ]              | P-point   no      |
|  +0.4 sigma  |        o temp 41 C (exp 39)           | Time to failure -- |
| temperature  |                                       | Operating pt  u   |
|  41 / 39     |   parts tint by sigma: ok/check/bad   | [Train 30 min]    |
| humidity ... |                                       |                   |
+--------------+---------------------------------------+-------------------+
| MEASURED vs EXPECTED trend (selected sensor), alarm band, P-point marker |
| [ Live ]  [ CWRU benchmark ]        Faults (sim only): [Imbalance][Loose]|
|                                                       [Bearing][Reset]   |
+--------------------------------------------------------------------------+
```

- Pins on the model use the existing `SENSOR_PART` map and the stage's pin support (`pinsRef`).
- A part's tint uses z_rms and z_temp from `/twin`: neutral under 2 sigma, check 2 to 3, bad above 3 (thresholds are my call, see below). Status is also given as word + icon, never colour alone (existing design rule in `DESIGN.md`).
- Clicking a sensor row or its pin selects it and drives the bottom trend chart.
- Untrained machine: the engine panel shows "Untrained" and the Train button, as `TwinHealth` does today. Offline machine: NO SIGNAL, pins show dashes.

## Data (all existing)
- `GET /devices/{id}/twin`: expected, measured, z_rms, z_temp, history. `GET /devices/{id}/engine`: hi, p_point, ttf_h, features. `GET /devices/{id}/health`: status and per-sensor verdicts. `POST /devices/{id}/engine/train`.
- Poll with `usePoll` every 3 s, same as `TwinHealth`.
- CWRU tab reads the recorded results in `docs/eval/cwru_*.json`, served as a static asset copied into the frontend at build time. It is a results view, not a live feed.

## Models
- Load `.glb` at runtime from `assets/models-detailed/` (copied to `frontend/public/models-detailed/` by a build step; **not** `frontend/public/models/`, which `npm run models` regenerates). Parts named `part_*`, pins `pin_*`, spin nodes `spin_*`, clip `Animation`/`run`.
- Spin only while the backend verdict says the machine runs (existing rule). Parts tint by emissive on the cloned material (status), never recoloured permanently.
- Android keeps its own generated models; nothing changes there.

## Follow-on (own phase, not this one)
Plant-floor screen (`#/floor` successor): 3D machine hall, floating status tags, summary table, built from the same `.glb` files. Mockup: artifact "NK Engineering Works machine hall (modelled)". Phase 28.

## Approaches considered
1. New web screen on existing parts. **Chosen.** Reuses the stage, models, endpoints.
2. Same plus whole-body colour contours. Rejected: invented field, fails the anti-goals.
3. Fold into the machine detail screen. Rejected: buries the twin-vs-reality story and keeps the fleet-card feel.

## Decisions by the user
Single machine at a time; audience is the FYDP examiners; data source is a mix (simulator for the fault story, real rig as proof of reality, CWRU as independent validation); web only; option 1.

## Calls I made (change any of these)
- Route and entry points as above.
- Which model a device gets comes from `asset_type` (motor, pump, compressor, generator, chiller); unknown types fall back to the existing generated model.
- Tint bands at 2 and 3 sigma.
- Fault strip uses the existing simulator control API and the simulator's own fault names; hidden for real sources.
- CWRU data copied into the frontend as JSON rather than served by the backend.

## Builder notes / open for the plan
- Confirm the sim-control endpoint that sets `imbalance`, `looseness`, `bearing_wear` (the simulator reads them from `sim_control.inject`; `routers/sim.py` INJECTORS must list them) and reuse it.
- Keep `assets/models-detailed/` out of `npm run models` (it only writes `frontend/public/models` and `android/.../assets/models`).
- `SENSOR_PART` maps sensors to part names of the old generated models; add a map for the detailed models' parts (`bearing_de`, `housing`, `terminal`, `casing`, `tank`, ...).
- Per `CLAUDE.md`, the plan must start by creating `phase/phase-27.md` before code.
- Verify in a real browser with the simulator running (fault injection raises sigma and tints the part), and once with the real rig if available. No unit tests for UI (project rule).
