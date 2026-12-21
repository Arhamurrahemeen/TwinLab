# Phase 28 — Plant floor screen

## Goal
`#/plant`: a computer-only 3D machine hall per plant (detailed models, status tags, click to open the Phase 27 console), plus a seeded demo plant "NK Demo Plant (Simulated)" so the floor is full for the FYDP defence. Design: `docs/superpowers/specs/2026-12-21-plant-floor-design.md`.

## Structure & steps
- Backend (field only): `layout: {x, z, rot}` optional on `backend/models/device.py` (create / update / response); confirm `/fleet` returns it.
- `seed_nk_works.py` (repo root, flat, idempotent): 8 simulated machines in plant "NK Demo Plant (Simulated)" with layout, thresholds, base values.
- `frontend/src/plant/`: `PlantStage.js` (scene, models, tags, picking, dispose), `Plant.jsx` (screen, picker, detail card, summary table), `plant.css`, `plantModel.js` (auto layout, pipe routing, tag copy).
- Route `#/plant[/<plant>]` in `App.jsx`, `openPlant` in `nav.js`, entry link from the fleet screen.
- Reuse `modelKeyFor` and the status chip grammar from `frontend/src/console/`.
- Docs: roadmap row in `CLAUDE.md`, console/plant variant note in `DESIGN.md`, "Actually achieved" below.

## Start commands
```powershell
docker compose up -d
.venv\Scripts\python seed_nfl.py
.venv\Scripts\python seed_nk_works.py
.venv\Scripts\python ingestion.py
.venv\Scripts\python simulator.py
cd backend; ..\.venv\Scripts\uvicorn main:app --reload --host 0.0.0.0 --port 8000
cd frontend; npm run dev        # http://localhost:5173/#/plant
```

## Expected outcome
- `#/plant` shows the NK Demo Plant (Simulated) hall with 8 machines, tags and a worst-first table; status equals `/fleet`.
- Fault injected on a machine changes its tag within a few polls; Reset clears it.
- Click tag -> detail card -> Open console. Plant picker switches halls; one-machine plants and machines without a model render.
- Dark and light verified in a real browser; lint and build pass; no renderer leak on re-entry.

---
## ✅ Actually achieved

**Shipped** (branch `phase-28-plant-floor`, built on Phase 27):
- `#/plant[/<plant name>]` (`frontend/src/plant/`): a 3D hall per plant (grated floor, back wall, beams, tank prop, pipes in blue / violet / grey), the detailed models cloned per machine, status tags (word + icon + pattern) from `/fleet` `health.status`, a DANGER / CHECK tint on the model, a selection frame, orbit and zoom, a plant picker, a detail card with "Open console", a worst-first summary table, dark and light themes. "Plant view" link on the fleet screen.
- Backend: optional `layout {x, z, rot}` on `DeviceCreate` / `DeviceUpdate` / `DeviceResponse` (the only backend change; `/fleet` already passed every registry field through). 94 existing tests still pass.
- `seed_nk_works.py`: the fictional demo plant NK Demo Plant (Simulated), 8 simulated machines with layout (3 motors, 2 pumps, genset, compressor, chiller); labelled DEMO PLANT / SIMULATED in the UI. Idempotent (ran twice: 8 machines, no duplicates).

**Verified in a real browser** (live stack): the NK hall shows all 8 machines with status equal to `/fleet`; SITE Karachi (2 machines, compressor DANGER from its temperature), Sharjah (1 machine with no model: crate + "no 3D model" tag), unknown plant message, picker switching 6 plants, tag -> card -> Open console, dark and light, 0 console errors. Live fault: imbalance on `NK-M-03` took the backend from OK to DANGER 44.6 s after injection (vibration 0.1 g, the threshold is critical so there is no CHECK stage), the tag, model tint and table row followed on the next poll, Reset recovered within 2 s. The offline injector turned `NK-P-02` NO SIGNAL after 62.7 s (dotted tag). With `/fleet` failing the hall stays and "Connection lost, retrying…" shows, clearing on recovery. 8 enter/leave cycles: canvas and tag counts constant, 0 warnings. `npm run lint` shows no warnings in the new files; `npm run build` passes.

**Deviations / gotchas**
- `hallBounds` has a 14 x 10 m minimum (the plan said footprint + 3 m only): a one-machine plant was cropped and the tank prop filled the frame.
- Camera distance factor 1.1 (the mockup-derived 1.3 left the hall small).
- The already-running simulator only picks up newly registered machines on its registry refresh timer, so the NK machines showed NO SIGNAL for a short while after seeding. I mistook that for a stopped simulator and started a second one, which double-published every simulated machine for roughly 12 minutes before I stopped it; ignore that window if the twin engine is trained on this machine's recent data (retrain on a clean window).
- Navigating to the same hash URL does not reload the page: Vite did not hot-apply stage changes, a manual reload was needed during checks.

**Deferred**
- Editing the layout in the UI, real CAD / scan import, multiple floors, phone layout, the real-rig machine inside a plant hall (the OmniteX Lab plant renders as one machine, not checked against a live rig), a CHECK stage for vibration (the vibration rule only raises DANGER).
- Not measured: behaviour with more than about 12 machines in one plant (automatic placement continues in rows of 4 at +5.8 m, not visually checked).

### Renamed and NFL machines removed (2026-12-21)
The demo plant was renamed from "NK Engineering Works" to "NK Demo Plant (Simulated)" (the old name clashed with the real collaborator, whose site visit and approval are still pending). The 5 NFL simulated machines were deleted from the registry, so the demo plant is the only simulated plant; `TL-B49244` (the real rig) is untouched. `seed_nfl.py` stays in the repo as a legacy script but is no longer part of the first-run steps. The sim-control Demo panel now targets `NK-G-01` and `NK-C-01`.
