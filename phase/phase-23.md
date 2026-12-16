# Phase 23 — Dashboard audit fixes (fleet screen)

## Goal
Fix the four real defects an audit of the web fleet screen found (2026-12-16, measured in a real
browser at 1440 and 390): a false "all clear" before alerts load, machine names cut off to the
identical "NFL …" prefix, a dead grid cell beside "Add machine", and sub-44px touch targets on phones.

## Structure & steps
`frontend/src/screens/Fleet.jsx`, `frontend/src/App.css` only. No backend or API change.
1. **False all-clear.** `usePoll` returns `data: null` until the first response. Fleet's "Needs attention"
   treated that as "no alerts" and printed "Nothing needs attention right now." Show "Checking alerts…"
   while `feed` is null, and "Can't load alerts right now." if the first load failed.
2. **Truncated names.** `.t__n` and `.rc__n` were `nowrap` + ellipsis, so both Karachi machines read
   "NFL SITE Karachi —…". Allow two lines (line-clamp 2) and set `title` to the full name.
3. **Dead grid cell.** With a lead tile the small tiles + Add tile fill two columns; an odd count left a
   bare slate cell. Add tile spans both columns when the count is odd (`t--wide`); reset to one column on phones.
4. **Touch targets.** At <=640px `.tab`, `.wm` and `.chat-fab` get `min-height: 44px`.

Out of scope (noted by the audit, not fixed here): `°C` typography, same-looking twin models for chiller
and cold storage, lead-tile twin size.

## Start commands
```powershell
docker compose up -d
.venv\Scripts\python ingestion.py
.venv\Scripts\python simulator.py
cd backend; ..\.venv\Scripts\uvicorn main:app --reload --host 0.0.0.0 --port 8000
cd frontend; npm run dev          # or: npm run build; npm run preview  (twinlab.omnitex.app via the tunnel)
```

## Expected outcome
- On first paint (throttle the network) the feed reads "Checking alerts…", never "Nothing needs attention".
- No two machine names look identical at 1440 or 390 (`.t__n` / `.rc__n` may wrap to two lines).
- Desktop grid has no empty slate cell; the Add tile is full width of the small-tile area when the count is odd.
- At 390px every button/link outside running text is >= 44px tall (checked by measuring `getBoundingClientRect`).

---
## ✅ Actually achieved
Shipped all four fixes (`Fleet.jsx`, `App.css`); verified in a real browser against the built preview, not just read.
- **False all-clear:** with `/alerts` held for 3 s the feed reads "Checking alerts…"; after load it shows the real list / "Nothing needs attention". A failed first load reads "Can't load alerts right now. Retrying."
- **Names:** `.t__n` / `.rc__n` wrap to two lines and carry `title`. No two names look alike at 1440 or 390 (both Karachi machines now read "…Air Compressor 2" / "…Standby Genset 1").
- **Dead cell:** Add tile spans both columns when the cell count is odd (measured 637 px wide at 1440; reset to full width at 390, no horizontal overflow).
- **Touch targets:** at 390 nothing outside running text is under 44 px (was 7 elements: tabs 38, logo 35, chat button 40).

Deviations / deferred:
- One name still clips at two lines: "NFL Kunri Sourcing — Red Chili Cold Storage" loses "Storage" on its small tile (full name in `title` + `aria-label`, and on the ribbon at 1440). A shorter registry name would fix it for good.
- Desktop pointer targets (tabs 38, logo 35, Floor view 41, chat 40) left as-is: the 44 px rule is scoped to <=640 px.
- Not done (audit polish): `°C` typography, chiller/cold-storage sharing one twin model, lead-tile twin size.
- Gotcha: the skill's full-page screenshot stitches a live page and showed overlapping tabs / duplicated cards that do not exist; fixed-viewport measurements in a real browser are the source of truth.
