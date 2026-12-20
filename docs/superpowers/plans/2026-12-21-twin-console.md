# Twin Console Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A web screen `#/console/<device_id>` that shows one machine's detailed 3D twin with sensor pins, measured vs expected values, the Phase 26 engine verdict, a simulator fault strip, and the CWRU validation tab.

**Architecture:** A new self-contained `frontend/src/console/` folder. Its own small three.js stage loads the committed `.glb` models at runtime (the existing `twin/stage.js` and `twin/models.js` stay untouched, so the fleet screens, the TV floor view and the Android app do not change). Data comes from the existing `/devices/{id}/health`, `/twin`, `/engine` endpoints through `usePoll`. No backend changes.

**Tech Stack:** React 19, Vite 8, three 0.170 (`GLTFLoader`, `SkeletonUtils`), existing `usePoll`. No new dependencies. Lint: `npm run lint` (oxlint).

**Spec:** `docs/superpowers/specs/2026-12-21-twin-console-design.md` (approved 2026-12-21). Phase file: `phase/phase-27.md`. Visual reference (flat dark/light look, copy, layout): the "TwinLab machine console" artifact; its source is `C:\Users\GuyThatDoesEveryThin\AppData\Local\Temp\claude\s\064951406180\scratchpad\v6.tpl.html` (may not survive, the spec's Look section is authoritative).

## Global Constraints

- Project rules (`CLAUDE.md`): `phase/phase-27.md` exists before code (done); no UI unit tests, no new test frameworks; flat, simple code, no DI containers; do not touch `ingestion.py`, `simulator.py`, the MQTT contract, alerting or push; do not edit `frontend/src/twin/stage.js` or `models.js`; Android app unchanged.
- Models are loaded from `/models-detailed/<key>.glb` (a copy of `assets/models-detailed/*.glb`). Never write into `frontend/public/models/` (`npm run models` regenerates it).
- Model naming contract: meshes `part_<name>`, pins `pin_<name>`, spin nodes `spin_<name>`; one animation clip per file, played on a mixer.
- Status is never colour alone: word + icon + pattern (DANGER solid bright red and throbbing, CHECK amber 135 degree hatch, OK outlined green, NO SIGNAL dotted grey). Clients never derive the alert status: the verdict chip and per-sensor status come from `/health`. Only the twin deviation bands (below) are computed client-side, and they are labelled "twin", not "alert".
- Twin deviation bands on |z|: `< 2` normal, `2 to < 3` check, `>= 3` danger (spec call).
- Look: flat, square corners (`border-radius: 0`), solid panels with 1 px hairlines, static grid background (160 px strong + 32 px fine lines), no blur / glow / box-shadow, dark and light themes, initial theme from `prefers-color-scheme`. Tokens: dark `--bg:#0C1117 --panel:#121922 --rule:#2B3644 --rule2:#3B4858 --ink:#EEF2F7 --ink2:#A3AFBF --ink3:#6F7C8D --acc:#4DA3FF --ok:#27E08F --warn:#FFC400 --warn-d:#9A7400 --bad:#FF3B2F`; light `--bg:#F3F5F8 --panel:#FFFFFF --rule:#C8D0DB --rule2:#9AA6B5 --ink:#0E1624 --ink2:#46546A --ink3:#7A8798 --acc:#1F6FEB --ok:#08A25F --warn:#FFB800 --warn-d:#E39A00 --bad:#E5121B`. Font: Archivo (already in `public/fonts`).
- Honesty: the CWRU tab shows engine ROC-AUC (mean over seeds, 0.979), RMS baseline 0.558, the quoted published reference 0.780 labelled "quoted, not re-run", and states that the fixed alarm threshold flags every healthy window under load shift. REAL SENSOR rigs show no fault strip and no fuel or load-current claims.
- Reduced motion: `prefers-reduced-motion` stops spin, throb and shake.

## Review Focus

- Machine with no detailed model (`asset_type` `cold_storage`, `storage`, unknown, missing): the screen must still render sensors and engine, with a plain "No 3D model for this machine type" note, never a blank or an exception.
- Untrained / idle / `no_signal` engine states (`/engine` `state` is not `ok`): panel shows the state and the Train button, tiles show dashes for expected and sigma, no `NaN` or `undefined` text.
- Offline machine (`health.status === 'no_signal'`): pins show dashes, model stops spinning, verdict chip says NO SIGNAL.
- Backend unreachable or a poll failing: last good values stay, a one-line "Connection lost, retrying" note appears; leaving the screen mid-load must not throw (disposed renderer, aborted fetches).
- WebGL unavailable or `.glb` 404: the data panels still work and the stage shows a one-line message; navigating away and back repeatedly must not leak renderers (dispose on unmount).

---

### Task 1: Copy the detailed models and CWRU results into the frontend

**Files:**
- Create: `frontend/scripts/copy-console-assets.mjs`
- Modify: `frontend/package.json` (scripts), `.gitignore` (root) 

**Interfaces:**
- Produces: `frontend/public/models-detailed/{motor,pump,compressor,genset,chiller}.glb` and `frontend/public/eval/cwru_3200.json`, served at `/models-detailed/*.glb` and `/eval/cwru_3200.json`. Both directories are git-ignored build outputs.

- [ ] **Step 1: Write `copy-console-assets.mjs`.** Resolve the repo root from `import.meta.url` (same approach as `scripts/build-models.mjs`), copy the five `.glb` files from `assets/models-detailed/` and `docs/eval/cwru_3200.json`, create target folders, print one line per file, exit non-zero with a clear message if a source file is missing.
- [ ] **Step 2: Wire it.** In `package.json` add `"console-assets": "node scripts/copy-console-assets.mjs"`, `"predev": "npm run console-assets"`, `"prebuild": "npm run console-assets"`. Add `frontend/public/models-detailed/` and `frontend/public/eval/` to the root `.gitignore`.
- [ ] **Step 3: Verify.** Run `cd frontend; npm run console-assets`. Expected: 6 files listed; `Get-ChildItem public/models-detailed` shows 5 `.glb`; `git status --short` shows neither folder. Delete `public/models-detailed` and confirm `npm run dev` recreates it (Ctrl-C after it starts).
- [ ] **Step 4: Commit** `scripts/copy-console-assets.mjs`, `package.json`, `.gitignore`: "console: copy detailed models and CWRU json into the frontend".

### Task 2: Model map and band logic

**Files:**
- Create: `frontend/src/console/consoleModel.js`

**Interfaces:**
- Produces (all pure, exported):
  - `modelKeyFor(assetType: string | undefined): 'motor'|'pump'|'compressor'|'genset'|'chiller'|null` — `motor`→motor, `pump`→pump, `compressor`→compressor, `genset` or `generator`→genset, `chiller`→chiller, anything else `null`.
  - `PART_FOR: Record<modelKey, Record<sensor, string>>` — sensor to the `part_` name that carries it (without the prefix) and `PIN_FOR` with the same shape giving the `pin_` name. Values: motor `{vibration:'bearing_de', temperature:'housing', load_current:'terminal', humidity:'housing'}`; pump `{vibration:'bearing_de', temperature:'casing', load_current:'terminal', humidity:'housing'}`; compressor `{vibration:'bearing_de', temperature:'housing', load_current:'terminal', humidity:'housing'}`; genset `{vibration:'housing', temperature:'exhaust', load_current:'terminal', fuel_level:'base', humidity:'housing'}`; chiller `{vibration:'housing', temperature:'coil', load_current:'terminal', humidity:'housing'}`. `PIN_FOR` uses the same names (a `pin_<name>` empty exists for each: bearing_de, bearing_nde, housing, terminal, base, plus casing on pump, tank on compressor, exhaust on genset); a name without a pin falls back to `housing`.
  - `bandOf(z: number | null | undefined): 'ok'|'check'|'danger'|'none'` per the Global Constraints bands (`none` for null/NaN).
  - `fmtSigma(z): string` — `'+1.4σ'`, `'−0.3σ'` (real minus), `'±0.0σ'` when `|z| < 0.05`, `'—'` for null/NaN.
  - `SENSOR_LABEL: Record<sensor, {name: string, unit: string}>`.

- [ ] **Step 1: Implement the module** exactly as above, no React import.
- [ ] **Step 2: Check it in Node (no test framework).** Run `node --input-type=module -e "import('./frontend/src/console/consoleModel.js').then(m=>{console.log(m.modelKeyFor('generator'),m.modelKeyFor('cold_storage'),m.bandOf(1.99),m.bandOf(2),m.bandOf(3),m.bandOf(null),m.fmtSigma(-0.3),m.fmtSigma(0.01))})"`. Expected: `genset null ok check danger none −0.3σ ±0.0σ`.
- [ ] **Step 3: `npm run lint`** passes. Commit "console: model map and twin deviation bands".

### Task 3: The 3D stage

**Files:**
- Create: `frontend/src/console/ConsoleStage.js`

**Interfaces:**
- Consumes: `PART_FOR`, `PIN_FOR` from Task 2; `/models-detailed/<key>.glb`.
- Produces:
  ```js
  mountConsoleStage(el: HTMLElement, opts: {
    modelKey: string, theme: 'dark'|'light', pinsEl: HTMLElement,
    onPick: (sensor: string|null) => void, onStatus: (s: 'loading'|'ready'|'error', msg?: string) => void,
  }) => {
    set(state: { running: boolean, tint: Record<string, 'check'|'danger'>, selected: string|null,
                 pins: Record<string, {label: string, band: string}> }): void,
    setTheme(theme: 'dark'|'light'): void,
    dispose(): void,
  }
  ```
  `tint` is keyed by part name (no prefix); `selected` is a part name.

- [ ] **Step 1: Renderer and scene.** Own `WebGLRenderer({alpha:true, antialias:true})` on a canvas appended to `el`, transparent clear colour (the CSS grid shows through), hemisphere + one directional light, intensity per theme, DPR capped at 2, `ResizeObserver` on `el`. Wrap renderer creation in try/catch: on failure call `onStatus('error', 'This browser could not start WebGL, so the 3D view is off.')` and return no-op handlers.
- [ ] **Step 2: Load the model.** `GLTFLoader().load('/models-detailed/'+modelKey+'.glb')`; on failure `onStatus('error', 'The 3D model could not be loaded.')`. Clone every mesh material (so tint never leaks between mounts). Fit the camera to the model bounding box (orbit `az 35, el 24`), contact-shadow blob under it (radial-gradient texture plane), no floor mesh.
- [ ] **Step 3: Orbit and pick.** Pointer-drag rotates (clamp elevation 6 to 78), wheel zooms (clamp distance), `touch-action: pan-y`. A click (movement under 5 px) raycasts the meshes; map the hit `part_<name>` back to a sensor via `PART_FOR[modelKey]` (first sensor whose part matches) and call `onPick(sensor)`; a click on nothing calls `onPick(null)`.
- [ ] **Step 4: Spin and shake.** One `AnimationMixer` playing every clip of the file. `set({running})` sets `mixer.timeScale` to `0.5` when running, `0` when not (and always `0` under reduced motion). Shake the root by at most 0.01 m while any tint is `danger` and not reduced motion.
- [ ] **Step 5: Tint and selection.** In the render loop, for each `part_<name>` mesh set emissive: `danger` `#FF2A1A` pulsing between 0.28 and 0.56 intensity; `check` `#FFC400` at 0.4; the selected part (when not tinted) `#4DA3FF` at 0.3; otherwise intensity 0.
- [ ] **Step 6: Pins.** For each sensor in `state.pins`, ensure a `<button class="cpin cpin--<band>">` inside `pinsEl` (create once, reuse, remove on dispose) showing `label`; each frame project the matching `pin_<name>` object's world position (`PIN_FOR`) to pixels and set `transform: translate(x px, y px) translate(-50%, -100%)`; hide the button when the pin is behind the camera. Buttons call `onPick(sensor)` on click. (The CSS for `.cpin` is in Task 5.)
- [ ] **Step 7: `setTheme` and `dispose`.** `setTheme` changes light intensities and shadow opacity only. `dispose` cancels the animation frame, disconnects the observer, removes listeners and pin buttons, disposes geometries, materials, textures and the renderer, and removes the canvas.
- [ ] **Step 8: Check.** `npm run lint`. Browser check comes with Task 5 (the stage has no screen yet). Commit "console: 3D stage with tint, pins, orbit".

### Task 4: Data hook and fault API

**Files:**
- Create: `frontend/src/console/useConsoleData.js`
- Modify: `frontend/src/api.js` (append two functions only)

**Interfaces:**
- Consumes: existing `getHealth`, `getTwin`, `getEngine`, `trainEngine` from `api.js`, `usePoll`.
- Produces:
  - `api.js`: `getSim(deviceId, signal): Promise<object>` (`GET /sim/{id}`) and `setFault(deviceId, name: 'imbalance'|'looseness'|'bearing_wear', on: boolean): Promise<object>` — reads the sim doc, then `PUT /sim/{id}` with `inject[name] = {active: true, since_ts: Date.now(), until_ts: Date.now() + 5*60_000, ramp_s: 20}` to start or `{active: false, until_ts: 0}` to stop (same shape as `sim-control/src/components/DeviceControl.jsx`; read that file for the exact `ramp_s` value and copy it).
  - `useConsoleData(id: string): { health, twin, engine, error: Error|null, train(): Promise<string>, reloadEngine(): void }` — three `usePoll` calls at 3000 ms keyed by `[id]`; `train()` calls `trainEngine(id, 30)` and resolves to the same user-facing note strings as `TwinHealth.jsx` (`Trained on N healthy windows.` / `Not trained: <reason>` / `Training failed: <message>`).

- [ ] **Step 1: Add `getSim` and `setFault`** to `api.js` using the existing `_get`/`BASE` helpers; `PUT` uses `fetch` with `Content-Type: application/json` like `trainEngine`.
- [ ] **Step 2: Implement `useConsoleData`.**
- [ ] **Step 3: Verify the endpoints by hand.** With the stack running, in a browser console on `http://localhost:5173`: `await (await fetch('/api/devices/<sim id>/twin')).json()` returns `state`; `await fetch('/api/sim/<sim id>')` returns an object with `inject`. Expected: no 404. (Find a sim id with `fetch('/api/fleet')`.)
- [ ] **Step 4: `npm run lint`.** Commit "console: data hook and simulator fault calls".

### Task 5: Console screen (live view) and route

**Files:**
- Create: `frontend/src/console/Console.jsx`, `frontend/src/console/console.css`, `frontend/src/console/TrendChart.jsx`
- Modify: `frontend/src/App.jsx` (route `console`), `frontend/src/nav.js` (`openConsole`), `frontend/src/screens/MachineDetail.jsx` (Console button)

**Interfaces:**
- Consumes: Tasks 2 to 4.
- Produces: `openConsole(id: string): void` in `nav.js` (`location.hash = '#/console/<encoded id>'`), `Console({ id }: { id: string })` default export, route `{screen: 'console', id}`. `App.jsx` renders `<Console id key={id}/>` and no `ChatPanel` for this route.

- [ ] **Step 1: Route.** Add the `console` case to `parse()` in `App.jsx` and the `openConsole` export to `nav.js`; add a "Console" button next to the existing header actions in `MachineDetail.jsx` calling it. (Fleet card entry is deferred: the machine detail is the entry point in this phase.)
- [ ] **Step 2: Layout in `Console.jsx`** (desktop only, min width 1100 px, no phone layout):
  - Top bar: "← Fleet" (`location.hash = '#/'`), brand, machine name and `asset_type`, tag `REAL SENSOR` (when `device.source === 'hardware'`, from `health`/fleet row) or `SIMULATED`, the verdict chip from `health.status` (DANGER / CHECK / OK / NO SIGNAL per the Global Constraints), Dark/Light toggle (state in the screen, class `data-theme` on its root, initial from `matchMedia`), tabs `Live` and `CWRU benchmark`.
  - Left panel "Sensors": one tile per sensor in `health.sensors`: icon, `SENSOR_LABEL` name, big measured value with unit, `fmtSigma(z)` and "twin <expected>" when `twin.state === 'ok'` (z and expected from `twin.z_rms` / `twin.expected.rms` for vibration and `twin.z_temp` / `twin.expected.temp` for temperature; other sensors show dashes). Tile outline blue when selected, band styling from `bandOf`; clicking selects.
  - Centre: the stage container, the pin layer, and the grid background; model messages from `onStatus`; for `modelKeyFor(...) === null` show "No 3D model for this machine type".
  - Right panel "Twin health" (only when `engine.state === 'ok'`; otherwise the state text and the Train button): `engine.hi` big, 20-segment bar coloured by band (`>= 0.7` ok, `>= 0.4` check, else danger; same cut-offs as `TwinHealth.jsx`'s `band`), `P-point` (`engine.p_point` yes/no), `Time to failure` (`engine.ttf_h` hours, with the label "trend extrapolation"), and one line `Twin flagged it N s before the alert` once `engine.p_point` is true and `health.status` is still `ok` (N from `engine.p_since` to now); Train button with note.
  - Bottom: `TrendChart` (selected sensor, last `twin.history` rows: measured line, expected line, CHECK/DANGER threshold line from `health.sensors[].check/danger` if present, vertical markers "Twin flags" at `p_since` and "Alert" when status first leaves ok), and the fault strip `Imbalance / Looseness / Bearing wear / Reset` shown only when `source !== 'hardware'`.
- [ ] **Step 3: Wire state to the stage.** `tint[part] = bandOf(z)` mapped through `PART_FOR` (`ok`/`none` produce no entry); `pins[sensor] = {label: '<icon> <value> <unit>', band}`; `running = health.running`; `selected = PART_FOR[modelKey][selectedSensor]`.
- [ ] **Step 4: CSS.** `console.css` implements the Look tokens, `.cpin` (square, 2 px ink border, white/panel background; `cpin--check` hatched amber; `cpin--danger` solid red throbbing), tile, panel, chips. Honour reduced motion.
- [ ] **Step 5: Verify in a real browser** (stack from `phase/phase-27.md` Start commands, a simulated generator machine): open `#/console/<id>`. Expected: model loads, pins follow rotation, tiles update every 3 s, theme toggle changes colours, no console errors, route Back works, repeated open/leave does not grow memory (check `performance.memory` or devtools after 10 round trips). Open a machine whose `asset_type` is `cold_storage`: note appears, data panels work.
- [ ] **Step 6: `npm run lint` and `npm run build`** both pass. Commit "console: live screen, route, pins and engine panel".

### Task 6: Fault strip, states and the demo check

**Files:**
- Modify: `frontend/src/console/Console.jsx`, `console.css`

**Interfaces:**
- Consumes: `setFault` (Task 4), `engine.state`.

- [ ] **Step 1: Fault buttons.** Each calls `setFault(id, name, true)`; `Reset` calls `setFault` with `false` for all three. The active fault button shows pressed. Errors show a one-line note; disabled while a call is in flight.
- [ ] **Step 2: States.** Untrained / idle / `no_signal` engine states render per the Review Focus (no `NaN`, no `undefined`); poll failure shows "Connection lost, retrying" and keeps the last values; `health.status === 'no_signal'` shows dashes in pins and stops spin.
- [ ] **Step 3: Demo check (acceptance).** Train the simulated machine healthy (Train button, state `ok`), click Bearing wear. Expected within about 60 s: sigma on the vibration tile climbs, `part_bearing_de` tints amber then red, health index falls, P-point turns yes, the "Twin flagged it N s before the alert" line appears; Reset returns it to normal. Record the observed lead time in `phase/phase-27.md`.
- [ ] **Step 4: Lint, build, commit** "console: fault strip, engine states, connection handling".

### Task 7: CWRU tab

**Files:**
- Create: `frontend/src/console/CwruTab.jsx`
- Modify: `frontend/src/console/Console.jsx`, `console.css`

**Interfaces:**
- Consumes: `/eval/cwru_3200.json` (`engine`: list of per-seed objects with `auc`, `false_alarm_rate_healthy`; `baseline_rms_3sigma`: object with `auc`, `false_alarm_rate_healthy`; `train_windows`, `test_fault_windows`).
- Produces: `CwruTab()` default export, fetches the JSON once.

- [ ] **Step 1: Implement.** Three horizontal bars on a 0.5 to 1.0 scale: "Twin engine (mean of N seeds)" = mean of `engine[].auc` (about 0.979), "Published reference (quoted, not re-run)" = 0.780, "RMS baseline" = `baseline_rms_3sigma.auc` (about 0.558). Beneath, one honest line: the fixed alarm threshold flags every healthy window under load shift (`false_alarm_rate_healthy` = engine value, shown as a percentage), so the strong number is the ranking, not an alarm. Source line: "CWRU bearing data, 3.2 kHz profile, N test fault windows". Loading and fetch-failure states are one-line messages.
- [ ] **Step 2: Mount** behind the `CWRU benchmark` tab; the stage is paused (unmounted) while this tab shows.
- [ ] **Step 3: Verify** in the browser: the numbers match `docs/eval/cwru_3200.md`; the limitation line is visible without scrolling at 1440 x 900.
- [ ] **Step 4: Lint, build, commit** "console: CWRU benchmark tab".

### Task 8: Docs and close-out

**Files:**
- Modify: `DESIGN.md`, `CLAUDE.md` (phase table row 27 only), `phase/phase-27.md`

- [ ] **Step 1: `DESIGN.md`:** add a short section "Console (dark and light)" with the Look tokens, the no-blur/no-glow/square rules and the status chip patterns, stating it applies only to `frontend/src/console/` and the floor screen.
- [ ] **Step 2: `CLAUDE.md`:** add one table row for Phase 27 (status ⬜ until the real-rig check, ✅ otherwise) and update the "Last updated" line; do not touch other sections.
- [ ] **Step 3: `phase/phase-27.md`:** append "✅ Actually achieved" (what shipped, the measured lead time, deferrals: fleet-card entry, real-rig check, phone layout, plant-floor screen = Phase 28, `part_fasteners` not tinted).
- [ ] **Step 4: Final checks.** `cd frontend; npm run lint; npm run build` pass; `git status` shows only intended files; Android untouched (`git diff --stat android` empty).
- [ ] **Step 5: Commit** "Phase 27: twin console".
