# Plant floor screen (Phase 28) — design

**Status:** awaiting approval · **Date:** 2026-12-21 · **Builds on:** Phase 27 twin console (`#/console/<id>`, PR #2)

## Intent
A computer-only screen that shows a plant as a 3D machine hall: the detailed models standing on a floor, a status tag on each (red / amber / green / grey), and a click that opens that machine's console. For the FYDP demo the story is "here is the plant, and here is the machine that needs you", and for buyers it is the Autodesk Tandem-style picture of what TwinLab sees. The control-room wall view `#/floor` stays as it is.

## Goals
- `#/plant` and `#/plant/<plant name>`: one hall per plant, with a plant picker in the top bar.
- Status on every machine comes from the backend (`/fleet` `health.status`), shown as word + icon + pattern, never colour alone.
- Click a machine or its tag: detail card (name, status, headline reading, "Open console"); the console opens at `#/console/<id>`.
- A summary table along the bottom, worst first, that selects the machine on click.
- Dark and light themes, same flat look as the console. Desktop only (min width 1100 px).
- A seeded demo plant, **NK Engineering Works**, so the hall is full for the defence.

## Non-goals
- Editing the layout in the UI, real CAD or scan import, multiple floors, phone layout.
- Replacing `#/floor` (the TV view).
- Any change to alerting, push, ingestion or the MQTT contract.

## Anti-goals (a failure even if it runs)
- Inventing status on the client, or showing demo machines as real. The demo plant is labelled SIMULATED / DEMO PLANT.
- Pipes or scenery in red / amber / green. Those colours mean status only.

## Approaches considered
- **A. One real plant per screen.** Honest, but real plants have 1–2 machines, so the hall looks empty.
- **B. A fictional demo plant only.** Looks full, but real machines never appear.
- **C (chosen). Plant picker + seeded demo plant.** Real plants stay honest; the demo plant fills the room for the defence. Costs one small registry field and a seed script.

## Calls I made (change any of them)
1. **Layout lives in the registry.** New optional field `layout: {x, z, rot}` (metres on the hall floor, rotation in degrees) on `DeviceCreate` / `DeviceUpdate` / `DeviceResponse`, passed through `/fleet`. Machines without it are placed automatically in two rows. Backend change is the field only.
2. **Demo plant by seed script.** `seed_nk_works.py` (flat, idempotent, same pattern as `seed_nfl.py`) registers 8 simulated machines in plant "NK Engineering Works": 3 motors, 2 pumps, a genset, a compressor, a chiller, each with vibration and temperature thresholds, so the real threshold rules give their status. Faults are injected from the console's fault strip.
3. **Models by `asset_type`**, the same map as the console (`modelKeyFor`). Storage and cold storage have no detailed model, so they get a plain crate with a "no 3D model" tag.
4. **Scene is ported from the v10 mockup** into `frontend/src/plant/`: grated floor, back wall, steel beams, header pipe with drops computed from each machine's position (so pipe ends meet the machines). Pipes are blue / violet / grey. Loaded models are cloned per machine from one load per type.
5. **Default plant** is the one with the most machines (NK Engineering Works after seeding); the picker lists every `plant` value in the fleet.
6. **Selection frame and tags** follow each machine's real footprint; hovered / selected / danger tags stack on top.

## Verification (in a real browser, dark and light)
- Hall shows all plant machines; seeded demo plant is full; status matches `/fleet`.
- Injecting a fault on one machine (console fault strip or sim-control) turns its tag red / amber within a few polls; Reset clears it.
- Click tag → detail card → Open console works. Plant picker switches halls. A plant with one machine and a machine with no model both render.
- Leaving and re-entering the screen does not leak renderers; polling pauses when the tab is hidden.
- `npm run lint` and `npm run build` pass; backend tests untouched and still green.

## Left to the builder
Exact tag copy, camera angles, and the automatic two-row placement spacing.
