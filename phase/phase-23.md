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

### Addendum (same day): status flapping on the two cold-storage machines
Symptom reported after the first deploy: NFL Kunri Red Chili Cold Storage kept flipping yellow (CHECK) <-> OK, and all machines went grey (NO SIGNAL) now and then.
- **Yellow flicker — cause:** `seed_nfl.py` set the simulated baseline of `NFL-SHJ-COLD-04` (-25 C) and `NFL-FSD-STOR-05` (5 C) exactly on their lower limits (-25 / 5). Simulator noise is +/-1 C, so about half the readings were out of limits and the verdict flipped every few seconds (measured: both flapped, the other three machines were steady). A stale "-5 offset (gen_on)" comment hid that the simulator no longer adds a warm-up offset to temperature.
- **Fix:** baselines moved mid-band (-20 C and 10 C); seed re-run (it `$set`s `sim_control`). Verified: 15 samples over 75 s, all five machines OK.
- **All grey — cause:** NO SIGNAL means no reading for `STALE_S` = 60 s (`backend/health.py`). `health.last_known` is in-memory, so any backend restart (including a uvicorn `--reload`) or a simulator restart turns every machine grey until fresh readings arrive. Not changed; expected behaviour after a restart.

### Verification run (2026-12-17, before merging into main)
Run against the live stack (Docker Mongo/Influx/Mosquitto, uvicorn, ingestion, simulator, Vite dev + preview, Cloudflare tunnel):
- **Static:** `compileall` on backend + root scripts OK; `backend/health.py` self-check passed; `test_simulator.py` OK; `oxlint` (frontend, sim-control) 0 errors (warnings pre-existing); `vite build` OK for frontend and sim-control.
- **Backend GET sweep:** all 14 parameterless GET routes 200 (slowest `/devices/{id}/health` 184 ms).
- **End-to-end (throwaway device `ZZ-TEST-01`):** MQTT -> WS bridge, last-known, discover, ingestion -> InfluxDB -> readings API; register / duplicate(400) / patch / empty patch(400) / delete(204->404); malformed JSON, non-numeric value, bad topic and a 1970 `ts` published and all services survived (`/ready` ok); Flux-injection ids and sensors rejected 4xx (never 500); out-of-range limit 422.
- **UI (Playwright, 1440 + 390):** 20/20 - fleet, ribbon, worst-first order, plant filter, machine detail + Back, TV floor view, Add dialog + Escape, chat open/close, phone overflow/columns/44 px, unknown machine id does not crash. Only console error was the intentional 404.
- **Push / validation:** token register + unregister 204, empty bodies 422, unknown sim device 404.
- **Public tunnel:** api + twinlab hosts 200, built bundle served, WebSocket through `wss://api.omnitex.app` delivers live readings. Cloudflare returns 403 (error 1010) to Python's default `urllib` user agent - a test-client artifact, not an app bug.
- **Not run:** Android JVM tests (no JDK / Android SDK on this machine), firmware build (no ESP-IDF shell), live Groq chat, FCM delivery (no credentials), `/sim/reset` (would erase the demo state).
- **Test-only wrinkle:** `ZZ-TEST-01` is deleted from the registry but still listed by discovery until the backend restarts (in-memory `last_known`).
