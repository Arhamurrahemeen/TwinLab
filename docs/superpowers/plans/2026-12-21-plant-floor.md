# Plant Floor Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `#/plant[/<plant>]`: a computer-only 3D machine hall per plant (detailed models, status tags, click to open the Phase 27 console) plus a seeded demo plant "NK Engineering Works".

**Architecture:** A new self-contained `frontend/src/plant/` folder with its own three.js scene (`twin/stage.js` and the console stage stay untouched). Machines and their status come from the existing `/fleet` (the backend verdict); a small optional `layout` field on the registry positions them. One new seed script registers the demo plant. No change to alerting, ingestion, engine or the MQTT contract.

**Tech Stack:** React 19, Vite, three 0.170 (`GLTFLoader`, `SkeletonUtils`), existing `usePoll`, FastAPI/pydantic, pymongo (seed script). Lint: `npm run lint` (oxlint).

**Spec:** `docs/superpowers/specs/2026-12-21-plant-floor-design.md` (approved 2026-12-21). Phase file: `phase/phase-28.md`. Mockup reference for the scene, tags and table (may not survive; the spec's look rules are authoritative): `C:\Users\GuyThatDoesEveryThin\AppData\Local\Temp\claude\s\064951406180\scratchpad\v10.tpl.html`.

## Global Constraints

- Project rules (`CLAUDE.md`): `phase/phase-28.md` exists before code (done); no UI unit tests, no new test frameworks; flat scripts stay flat (`seed_nk_works.py` mirrors `seed_nfl.py`); do not touch `ingestion.py`, `simulator.py`, alerting, push or the MQTT contract; do not edit `frontend/src/twin/*` or `frontend/src/console/*`; Android unchanged; never commit `backend/.env`.
- Models load from `/models-detailed/<key>.glb` (already copied by `npm run console-assets`; nothing new to copy). Machine type to model key: `modelKeyFor(asset_type)` from `frontend/src/console/consoleModel.js` (import it, do not copy it). Models are metres, Y-up, machine length along X, floor at y=0.
- Status always comes from `/fleet` `health.status` (`danger | check | ok | no_signal`); the client never derives it. Tags show word + icon + pattern: DANGER solid red throbbing, CHECK amber 135 degree hatch around a word window, OK outlined green, NO SIGNAL dotted grey. Pipes and scenery are blue / violet / grey, never red, amber or green.
- Look: same flat dark/light tokens and rules as `frontend/src/console/console.css` (square corners, 1 px hairlines, static grid, no blur/glow/shadow; reduced motion respected). Reuse the console's CSS variables by giving the plant root the same `.console`-style token block under its own class `.plant` (copy the token lines, do not import console.css). Namespace every class `p-*` or `pchip*`: the app's global `.chip` and bare `button` rules leak in otherwise (seen in Phase 27); reset buttons with `:where(.plant) button`.
- Desktop only, min width 1100 px. Demo plant is labelled `SIMULATED` and `DEMO PLANT`; real plants are never labelled demo.
- Seed script style: flat, idempotent upsert by `device_id`, `run_hours` only `$setOnInsert`, never commit credentials.

## Review Focus

- Plant with one machine, with zero registered layout, or with machines sharing a `layout` position: all render, none overlap the picker or the table; shared positions are nudged apart, not stacked.
- Machine types with no detailed model (`storage`, `cold_storage`, unknown, missing `asset_type`): a crate placeholder and a "no 3D model" tag, never a blank, an exception or a missing tag.
- `/fleet` slow, failing or empty: last good hall stays with "Connection lost, retrying"; empty fleet shows a one-line message, not a blank canvas; unknown `#/plant/<name>` shows "No such plant" and the picker.
- Status changes while a machine is selected (OK to DANGER, to NO SIGNAL): tag, card and table update in the same poll; selection survives; a removed machine clears the selection.
- WebGL unavailable or a `.glb` 404: tags and table still work and say the 3D view is off; leaving and re-entering the screen repeatedly must not leak renderers or WebGL contexts, and a hidden tab pauses polling.

---

### Task 1: Registry `layout` field

**Files:**
- Modify: `backend/models/device.py`

**Interfaces:**
- Produces: optional `layout: Optional[Dict[str, float]] = None` (keys `x`, `z` in metres, `rot` in degrees) on `DeviceCreate`, `DeviceUpdate` and `DeviceResponse`; `/fleet` already returns every registry field through `_public`, so nothing else changes.

- [ ] **Step 1: Add the field** to the three classes in `backend/models/device.py` next to `engine_u`, with a one-line comment (`Phase 28: position on the plant hall floor, metres/degrees; unset = auto-placed`).
- [ ] **Step 2: Verify the model.** Run `.venv\Scripts\python -c "from backend.models.device import DeviceCreate as D; print(D(device_id='x',name='x',location='x',sensors=[],layout={'x':1.5,'z':-2,'rot':90}).layout)"` (use `cd backend` if the import path needs it). Expected: `{'x': 1.5, 'z': -2.0, 'rot': 90.0}`.
- [ ] **Step 3: Run the existing backend tests.** `.venv\Scripts\python -m pytest tests -q`. Expected: same pass count as before the change (no new tests: a one-field model change).
- [ ] **Step 4: Commit** "plant: optional layout field on the device registry".

### Task 2: Demo plant seed script

**Files:**
- Create: `seed_nk_works.py` (repo root)

**Interfaces:**
- Produces: 8 registry docs + `sim_control` docs for plant `NK Engineering Works`, all `source: "simulator"`, each with a `layout`. Device ids and positions (metres, the mockup's two rows): `NK-M-01` motor (-5.7, -3.5), `NK-M-02` motor (-1.9, -3.5), `NK-P-01` pump (1.9, -3.5), `NK-G-01` genset (5.7, -3.5), `NK-C-01` compressor (-5.7, 2.3), `NK-CH-01` chiller (-1.9, 2.3), `NK-M-03` motor (1.9, 2.3), `NK-P-02` pump (5.7, 2.3); every `rot` is 0 (the stage owns the 180 degree turn that faces the pump, compressor and genset models toward the camera).

- [ ] **Step 1: Mirror `seed_nfl.py`** (read its structure, `_contact`, `_default_ctrl`, upsert pattern) and write `DEVICES` for the 8 machines. Fields: `name` like `NK Engineering Works - Motor 1`, `location: "NK Engineering Works"`, `plant: "NK Engineering Works"`, `asset_type` (`motor | pump | genset | compressor | chiller`), `criticality`, vendor fields, `contacts` with one owner. Sensors: `["temperature", "load_current", "accel_x", "accel_y", "accel_z", "vibration", "vib_peak", "vib_crest", "vib_kurtosis", "vib_1x", "vib_2x", "vib_3x", "vib_resid"]` (the same simulated vibration feature set `NFL-SITE-COMP-02` uses); genset adds `fuel_level`. Thresholds: temperature max mid-band above base (base sits mid-band, not on a limit, or it flaps OK/CHECK); `load_current` max; `vibration` `{"min": None, "max": 0.10}` with `base_values.vibration` 0.04 so an imbalance fault (about 3x) breaches it and a bearing-wear fault (about 1.4x) does not, which keeps the demo story (twin sees wear before the threshold ever would).
- [ ] **Step 2: Run it twice.** `.venv\Scripts\python seed_nk_works.py` then again. Expected: `[SEED] upserted NK-...` x8 and `[OK]` both times, no duplicates (`curl localhost:8000/fleet | python -c "import json,sys; print(sum(d['plant']=='NK Engineering Works' for d in json.load(sys.stdin)))"` prints 8 after both runs).
- [ ] **Step 3: Check status and layout come through.** With the simulator running a minute: `curl localhost:8000/fleet` shows the 8 machines with `layout` and `health.status` `ok` (a few may start CHECK if a base is mis-set: fix the base, not the threshold). Expected: all `ok`, none `no_signal` after the simulator picks them up.
- [ ] **Step 4: Commit** "plant: seed the NK Engineering Works demo plant".

### Task 3: Plant model (pure logic)

**Files:**
- Create: `frontend/src/plant/plantModel.js`

**Interfaces:**
- Consumes: `modelKeyFor` from `../console/consoleModel`; a fleet row shape `{device_id, name, asset_type, plant, layout?, health: {status, headline, since_ms?}}`.
- Produces (pure, exported):
  - `plantsOf(fleet): {name: string, count: number, worst: string}[]` — one entry per distinct `plant` (fall back to `location` when `plant` is missing), sorted by count descending then name.
  - `defaultPlant(fleet): string | null` — the plant with the most machines.
  - `placeMachines(rows): {id, x, z, rot}[]` — uses `layout` when present; machines without it go to two automatic rows (spacing 3.8 m on x, rows at z = -3.5 and 2.3, up to 4 per row, more rows continue at +5.8 m); two machines sharing a position are nudged 0.9 m apart along z.
  - `hallBounds(placed): {minX, maxX, minZ, maxZ}` — footprint of the placed machines plus a 3 m margin, used to size the floor, wall and camera.
  - `pipeRoutes(placed): {x1,z1,x2,z2}[]` — a header run along the back wall plus one drop from the header to each machine (so pipe ends meet machine centres).
  - `worstFirst(rows)` — sort by `danger, check, no_signal, ok`, then name.
  - `tagText(row): {id: string, word: string, detail: string | null}` — id is the short label (`device_id` without the plant prefix), word is the status word, detail is `health.headline` for `danger`/`check` only.

- [ ] **Step 1: Implement the module** exactly as above, no React or DOM imports.
- [ ] **Step 2: Check in Node (no test framework).** Run `node --input-type=module -e "import('./frontend/src/plant/plantModel.js').then(m=>{const f=[{device_id:'A',plant:'P1',asset_type:'motor',health:{status:'ok'}},{device_id:'B',plant:'P1',asset_type:'pump',layout:{x:0,z:0,rot:0},health:{status:'danger',headline:'Vibration 0.2 g'}},{device_id:'C',plant:'P2',asset_type:'storage',layout:{x:0,z:0,rot:0},health:{status:'check'}}];console.log(JSON.stringify(m.plantsOf(f)),m.defaultPlant(f),JSON.stringify(m.placeMachines(f.slice(0,2))),m.worstFirst(f).map(r=>r.device_id).join(''),JSON.stringify(m.tagText(f[1])))})"` and read the output. Expected: `plantsOf` lists P1 (2, worst danger) then P2 (1); `defaultPlant` is `P1`; A is auto-placed at (-5.7, -3.5) and B stays at (0, 0); `worstFirst` gives `BCA`; `tagText` gives `{"id":"B","word":"DANGER","detail":"Vibration 0.2 g"}`. Also check two machines with the same `layout` come back at positions 0.9 m apart.
- [ ] **Step 3: `npm run lint`** passes with no warnings in `plant/`. Commit "plant: layout, pipes and tag logic".

### Task 4: The 3D hall

**Files:**
- Create: `frontend/src/plant/PlantStage.js`

**Interfaces:**
- Consumes: `modelKeyFor` (console), `placeMachines`/`hallBounds`/`pipeRoutes` outputs (Task 3), `/models-detailed/<key>.glb`.
- Produces:
  ```js
  mountPlantStage(el: HTMLElement, opts: {
    theme: 'dark'|'light', tagsEl: HTMLElement,
    onPick: (deviceId: string|null) => void, onStatus: (s: 'loading'|'ready'|'error', msg?: string) => void,
  }) => {
    set(state: { machines: {id, assetType, x, z, rot, status, tag: {id, word, detail}}[], selected: string|null }): void,
    setTheme(theme): void,
    dispose(): void,
  }
  ```

- [ ] **Step 1: Renderer, scene, resize.** Own `WebGLRenderer({alpha:true, antialias:true})`, DPR capped at 2, transparent clear colour (the CSS grid shows through), hemisphere + directional lights per theme; creation wrapped in try/catch returning no-op handlers and `onStatus('error', 'This browser could not start WebGL, so the 3D view is off.')`.
- [ ] **Step 2: Room.** From `hallBounds`: a grated floor plane, a back wall with a few cabinets, overhead steel beams, one storage-tank prop pushed to a free corner (not behind the machines), pipes from `pipeRoutes` in blue / violet / grey. Rebuild the room only when the bounds change.
- [ ] **Step 3: Machines.** Load each needed model key once (`GLTFLoader`), clone per machine with `SkeletonUtils.clone`, give each clone its own materials and its own `AnimationMixer`; place at `(x, 0, z)` with `rot`. The pump, compressor and genset models are turned by 180 degrees so their detailed side faces the default camera (as in the mockup). A machine whose `modelKeyFor` is null gets a plain crate (box with a base) and a tag word suffix "no 3D model". Spin (`timeScale` 0.5) only while the machine's status is not `no_signal`; none under reduced motion. A `.glb` 404 degrades that type to the crate and calls `onStatus('error', 'Some 3D models could not be loaded.')` without hiding tags.
- [ ] **Step 4: Camera, pick, selection.** Orbit by drag, zoom by wheel (clamped), default framing from `hallBounds` so all machines fit, `dist/az/el` like the mockup (`az 10, el 27`) with the target shifted left so a right-hand detail card does not hide machines. A click (under 5 px of movement) raycasts the machine groups and calls `onPick(id)`; clicking empty floor calls `onPick(null)`. Selected machine gets a rectangular frame on its real footprint (bbox of the clone, centred), and DANGER/CHECK machines get an emissive tint (red pulsing / amber) like the console.
- [ ] **Step 5: Tags.** One `<button class="ptag ptag--<status>">` per machine inside `tagsEl`, text from `tag` (`id` + word, plus `detail` when present), positioned each frame by projecting the top of the machine's bbox; stacking order: hovered / selected, then danger, then check, then the rest. Buttons call `onPick(id)`. Hidden when behind the camera.
- [ ] **Step 6: `dispose`.** Cancel the frame loop, disconnect observers, remove listeners and tag buttons, dispose geometries, materials, textures, mixers and the renderer, remove the canvas; a load callback arriving after dispose does nothing.
- [ ] **Step 7: `npm run lint`** passes with no warnings in `plant/`. Browser check comes with Task 5. Commit "plant: 3D hall with models, pipes, tags and picking".

### Task 5: Plant screen and route

**Files:**
- Create: `frontend/src/plant/Plant.jsx`, `frontend/src/plant/plant.css`
- Modify: `frontend/src/App.jsx`, `frontend/src/nav.js`, `frontend/src/screens/Fleet.jsx`

**Interfaces:**
- Consumes: `getFleet` (`../api`), `usePoll`, Task 3 helpers, Task 4 `mountPlantStage`.
- Produces: `Plant({ plant }: { plant?: string })` default export; route `{screen: 'plant', plant?: string}` for `#/plant` and `#/plant/<encoded name>`; `openPlant(name?: string)` in `nav.js`; `App.jsx` renders `<Plant plant key={plant} />` and no `ChatPanel` for this route; a "Plant view" link on the fleet screen header next to the existing floor link.

- [ ] **Step 1: Route.** `parse()` handles `plant` (decode the name), `openPlant`, the fleet link. Selecting a plant in the picker updates the hash with `openPlant(name)`.
- [ ] **Step 2: Screen.** Top bar: back link `← Fleet`, brand, plant picker (a native `<select>` styled flat; entries from `plantsOf` with their count and a worst-status word), the `SIMULATED` / `DEMO PLANT` tag for plants whose machines are all simulated and whose name is `NK Engineering Works`, status counts as chips, Dark/Light switch (initial from `prefers-color-scheme`), a `Connection lost, retrying…` note when `usePoll` errors. Centre: stage + tags layer + grid background, with the stage's `onStatus` message shown when it errors. Right: detail card for the selected machine (name, status chip, `health.headline`, plant, source tag, **Open console** link to `#/console/<id>`; Escape or an empty-floor click clears it). Bottom: summary table of the plant's machines, `worstFirst`, columns status, machine, type, reading (`health.headline`); a row click selects the machine.
- [ ] **Step 3: Data wiring.** `usePoll(getFleet, 3000)`; filter rows to the chosen plant (`plant` or the `location` fallback); `placeMachines` and `tagText` to build the stage state; the default plant when none is in the URL; an unknown plant name shows "No such plant" with the picker; an empty fleet shows a one-line message. The stage is mounted once per screen and updated with `set(...)`; selection is by `device_id` and clears if the machine disappears.
- [ ] **Step 4: CSS.** `plant.css` with the token block and rules from Global Constraints (`.plant`, `p-*`, `pchip*`, `ptag*`, `:where(.plant) button` reset).
- [ ] **Step 5: Verify in a real browser** (stack from `phase/phase-28.md` Start commands, 1440 x 900): open `#/plant`. Expected: NK Engineering Works hall with 8 machines, tags and a worst-first table; every tag's status equals the `/fleet` `health.status` (compare with a `fetch('/api/fleet')`); switch the picker to `SITE Karachi` (2 machines) and `Sharjah` (1 machine, no model: crate + "no 3D model"); click a tag: card shows and Open console reaches `#/console/<id>`; dark and light both clean; zero console errors.
- [ ] **Step 6: `npm run lint` and `npm run build`** pass. Commit "plant: screen, picker, detail card, summary table and route".

### Task 6: Live status, edge states and leak check

**Files:**
- Modify: `frontend/src/plant/Plant.jsx`, `PlantStage.js`, `plant.css` as the checks require

- [ ] **Step 1: Live fault.** In the console for `NK-M-03` inject Imbalance (about 60 s ramp); return to `#/plant`. Expected: its tag turns CHECK then DANGER from `/fleet` within a few polls, the table row moves to the top, its model tints; Reset clears it back to OK. Record the observed times in `phase/phase-28.md`.
- [ ] **Step 2: Edge states.** With the simulator stopped for a minute a machine goes NO SIGNAL (dotted grey tag, spin stops); selecting a machine and then stopping the backend keeps the last hall and shows "Connection lost, retrying…"; `#/plant/Nowhere` shows "No such plant"; a machine with an invalid `layout` (strings) is auto-placed, not an exception.
- [ ] **Step 3: Leak check.** In the browser, cycle `#/plant` and `#/` 8 times and count `canvas` elements and warnings: expected a constant count and 0 errors or WebGL warnings.
- [ ] **Step 4: Lint, build, commit** "plant: live status, edge states, no renderer leak".

### Task 7: Docs and close-out

**Files:**
- Modify: `CLAUDE.md` (phase table row 28 + last-updated line), `DESIGN.md` (one line: the plant screen shares the console variant), `phase/phase-28.md`

- [ ] **Step 1:** Add the Phase 28 row to the `CLAUDE.md` roadmap table and update the "Last updated" line; add `seed_nk_works.py` to the first-run line in section 3 (`.venv\Scripts\python seed_nk_works.py   # optional: the NK Engineering Works demo plant`). In `DESIGN.md`'s console-variant section add that `frontend/src/plant/` uses it too.
- [ ] **Step 2:** Append "✅ Actually achieved" to `phase/phase-28.md` (what shipped, observed fault timings, deviations, deferrals: real-plant layout editing, phone, scanned CAD, model-less types shown as crates).
- [ ] **Step 3: Final checks.** `cd frontend; npm run lint; npm run build` pass; `.venv\Scripts\python -m pytest tests -q` unchanged; `git status` shows only intended files; `git diff --stat main... -- android backend/engine` is empty.
- [ ] **Step 4: Commit** "Phase 28: plant floor screen" with the spec and plan files.
