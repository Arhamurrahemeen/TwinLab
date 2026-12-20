# Phase 28 — Plant floor screen

## Goal
`#/plant`: a computer-only 3D machine hall per plant (detailed models, status tags, click to open the Phase 27 console), plus a seeded demo plant "NK Engineering Works" so the floor is full for the FYDP defence. Design: `docs/superpowers/specs/2026-12-21-plant-floor-design.md`.

## Structure & steps
- Backend (field only): `layout: {x, z, rot}` optional on `backend/models/device.py` (create / update / response); confirm `/fleet` returns it.
- `seed_nk_works.py` (repo root, flat, idempotent): 8 simulated machines in plant "NK Engineering Works" with layout, thresholds, base values.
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
- `#/plant` shows the NK Engineering Works hall with 8 machines, tags and a worst-first table; status equals `/fleet`.
- Fault injected on a machine changes its tag within a few polls; Reset clears it.
- Click tag -> detail card -> Open console. Plant picker switches halls; one-machine plants and machines without a model render.
- Dark and light verified in a real browser; lint and build pass; no renderer leak on re-entry.
