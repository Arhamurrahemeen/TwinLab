# Phase 22 — Reliability & performance hardening (backend, ingestion, web, Android)

## Goal
Make every layer degrade gracefully and stay fast under load: no blocking I/O on the backend event loop,
no silently dropped pushes, services that survive a broker/DB restart, polling that stops when nobody is
looking (phone battery/data), and a web bundle that caches. Measured before/after, not guessed.

Baseline (2026-12-02, 5 devices, local stack): `/health` p50 2 ms but **max 3.8 s** while 12 chart/RUL
requests run (sync InfluxDB on the event loop); web bundle one 824 kB chunk (222 kB gz); Firebase
double-init race dropped a startup alert's push (seen in `logs/backend.log`).

## Structure & steps
**Backend (`backend/`)**
1. `routers/readings.py`, `routers/rul.py`, `routers/chat.py` — run InfluxDB queries + the Groq call in `asyncio.to_thread`; one Groq client.
2. `push.py` — lock around Firebase init (race dropped a push).
3. `main.py` — MQTT subscriber retries the first connect with backoff (was: one failed connect = no live data until restart); track connected state; snapshot `last_known` reads (MQTT thread mutates it).
4. `routers/ws.py` — concurrent fan-out with a per-send timeout, prune dead sockets, clean up on any receive error.
5. `db/mongo.py` — server-selection timeout (fail fast, not 30 s hangs) + indexes at startup (`devices.device_id` unique, `alerts` by device+time and by time, `push_tokens.token` unique, `sim_control.device_id`).
6. `main.py` — `/ready` reports mongo / influx / mqtt; `/health` stays a cheap liveness check (Android Settings uses it).

**Ingestion (`ingestion.py`, stays flat)**
7. Batched async writes (was one synchronous HTTP write per reading on the MQTT thread); first-connect retry; wall-clock guard: a `ts` more than a day off server time (ESP32 whose SNTP failed → 1970) is replaced with receive time. Source-agnostic, no device special-casing.

**Web (`frontend/`)**
8. `hooks/usePoll.js` — no overlapping requests, request timeout, ignore responses from old deps, pause while the tab is hidden and refresh on return.
9. `hooks/useDeviceSocket.js` — exponential backoff + jitter, reconnect immediately when the browser comes back online.
10. `vite.config.js` — split three.js into its own long-cached chunk; lazy-load the two modals.
11. `twin/stage.js` — cache the reduced-motion media query (was re-created per view per frame).

**Android (`android/`)**
12. ViewModels poll only while their screen is visible (`subscriptionCount`), so a backgrounded app stops hitting the backend every 3 s.
13. `TwinLabApi` — one shared OkHttp/Ktor client with connect/request timeouts; old client closed when the URL changes.
14. `Twin3D.kt` — destroy the replaced `ModelNode` when status re-dyes/greys a twin (native Filament leak); no per-frame allocations in `applyGlow`.

## Start commands
```powershell
docker compose up -d
.venv\Scripts\python ingestion.py
.venv\Scripts\python simulator.py
cd backend; ..\.venv\Scripts\uvicorn main:app --host 0.0.0.0 --port 8000
cd frontend; npm run build; npm run preview
# Android: $env:JAVA_HOME="$env:USERPROFILE\.jdks\jbr-21.0.11"; cd android; .\gradlew :app:testDebugUnitTest :app:installDebug
```

## Expected outcome
- Bench (`/health` probed while 12 heavy requests run): max latency stays in tens of ms, not seconds.
- `python backend/health.py` and `python backend/alerts.py` self-checks still pass.
- Stop Mosquitto, start backend + ingestion, start Mosquitto: both connect on their own and data flows.
- `/ready` shows each dependency; a killed Mongo makes it report down within ~3 s instead of hanging.
- Web build: three.js in its own chunk; app chunk well under 100 kB gz.
- Realme: app backgrounded → backend log shows no more `/fleet` polls from the phone; foreground → resumes at once. Twin status flips don't crash; JVM unit tests pass.

---
## ✅ Actually achieved
**Measured (same bench, `/health` probed while 6 readings + 6 RUL requests run):**

| | Before | After |
|---|---|---|
| `/health` max latency under load | 3810 ms | ~40 ms |
| 12 heavy Influx requests, wall time | 4305 ms | ~550 ms (7.8×) |
| one `/readings` 300 pts / 1 h | 148 ms | ~90 ms |
| web app chunk | 824 kB (222 kB gz, incl. three) | 232 kB (73 kB gz) + three 593 kB (150 kB gz, cached across deploys) |

**Shipped**
- Backend: Influx + Groq calls off the event loop through one helper, `db.influx.run_blocking` (max 3 concurrent, GIL fairness). **Biggest single win was not planned:** profiling showed 2/3 of every query was `dateutil` parsing `_time/_start/_stop`; swapped in stdlib `fromisoformat` via the client's documented `date_helper` hook (self-check in `db/influx.py`). Firebase init lock (race dropped a startup alert's push — seen in the log). MQTT subscriber survives a broker that's down at start (backoff) + `on_disconnect` state. WS manager: concurrent fan-out, 2 s send timeout, dead sockets pruned, cleanup on any receive error. Mongo 3 s server-selection timeout + indexes; `DuplicateKeyError` → clean 400. `/ready` (mongo/influx/mqtt, 503 when degraded). `last_known` snapshots against the MQTT thread.
- Ingestion: batched async writes (500 / 1 s, retry w/ backoff, flush on Ctrl+C), first-connect retry, clock guard (ts > 1 day off → receive time). Simulator: connect retry. Verified: all three started with Mosquitto stopped, recovered on their own when it came back; 11k+ batched readings, 0 write errors.
- Web: `usePoll` (no overlap, 8 s abort, stale-response drop, pauses while tab hidden — verified 2 polls visible / 0 hidden / instant refresh on return), WS backoff + jitter + reconnect on `online`, three.js own chunk, cached reduced-motion query. Fixed a pre-existing TrendChart negative-width `<rect>` (onset newer than last point) found during the browser check.
- Android: `pollWhileObserved` (polls only while a screen collects; JVM test `PollingTest`), Ktor timeouts 5 s connect / 8 s request, old client closed on URL change, `Twin3D` frees replaced models (`ModelLoader` keeps every asset for app lifetime — confirmed by `javap`; each status re-dye leaked one) + no per-frame colour allocs. 10/10 JVM tests pass, debug APK builds.

**Deviations / deferred**
- Lazy-loading the two modals skipped: ~10 kB, not worth a Suspense boundary.
- **Realme on-device check not done** — the phone dropped off adb mid-session and the Cloudflare tunnel was down (1033). Pending: install, background the app and confirm `/fleet` polls stop in `logs/backend.log`, flip a machine OK↔DANGER repeatedly (sim injector) and watch `adb shell dumpsys meminfo com.omnitex.twinlab` stay flat with no SIGSEGV.
- Release build still `isMinifyEnabled = false`; R8 needs keep rules for Ktor/serialization/SceneView and a signing config — its own change.

**Gotchas**
- `Stop-Process` filtered on command line "uvicorn" also matched the bash running it — filter on process name first.
- Heredoc-written Python turned `r"\1"` into a literal `\x01`; the `db/influx.py` self-check caught it (timestamps silently lost microseconds). Rewrote as a lookbehind with no backreference.
