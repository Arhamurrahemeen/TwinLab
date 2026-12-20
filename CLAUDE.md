# CLAUDE.md — TwinLab

> Read automatically by Claude Code at the start of every session in this directory.
> This file holds **durable, always-true** context only. Phase detail lives in `phase/`.
> Keep this file lean. When something here goes stale, fix it — don't append.

---

## 1. What TwinLab is

**TwinLab** (one word, capital T and L — *not* "TwinLab AI") is a **Predictive Maintenance (PdM) platform** — non-invasive condition monitoring + a live digital-twin view of critical machines, bilingual push alerts on its own Android app, priced in PKR. Category corrected from "SCAPM" 2026-09-05 (see vault `TwinLab_Identity.md`) — PdM is the term the real comparables (Augury, Petasense) use; "digital twin" is a feature, not the category. Architecturally **APM 4.0** (wireless condition monitoring + standalone cloud, non-invasive install) vs the incumbents' APM 3.0 (Siemens MindSphere / GE Predix / IBM Maximo / PTC ThingWorx — deep OT integration required). Built by **OmniteX** (Pakistan; founder Muhammad Arham Rajput). Currently past Phase 23 of the MVP v2 rebuild (Phase 19's file is still open; Phase 22 awaits its on-device check). **No active incubation track** — NIC Hyderabad C9, NIC Karachi C16 and SEIC Karachi C2 all closed, not selected (confirmed 2026-10-06). OmniteX sits in ORIC DUET RPDU Cohort 2 (NASTP office).

**Lead vertical: Textile + FMCG enterprise plants** (locked 2026-08-10) — SCADA-present plants with non-invasive coverage gaps (gensets, compressors, chillers, HVAC, older lines), running in parallel with an SME feeder motion (hospitals, guest houses, general SME). **Genset is a supported machine and feeder/service offering, no longer the wedge.**

- **TwinLab Pro** — asset monitoring for SME / asset-heavy operations and enterprise Textile+FMCG plants.
- **TwinLab Edu** — parked; relaunched as its own venture, **OmniTwin** (see vault `OmniTwin/Overview.md`). Not a TwinLab track anymore.

**One-line buyer pitch:** *"We give Pakistani industries and SMEs a digital-twin view of their critical machines — non-invasive sensors that flag failure before it happens, pushed to your phone in Roman Urdu. PKR-billed, not USD-billed."*

**Who buys vs who uses:** the owner is the **buyer, not the user** — he receives **push notifications on the TwinLab Android app** (`android/`), which is also where he sees the asset list and per-asset digital twin. The web dashboard is for the maintenance/ops head or owner's son. Design for both separately. (Twilio/WhatsApp was the alert channel through Phase C–G; retired in Phase 14.)

**The real competitor is the spreadsheet and the ledger** — not Siemens / GE Predix / AVEVA. Never frame TwinLab as a cheap Western-platform clone. We **complement** existing workflows; we never ask the owner to change how he works.

**Brand:** logos and design tokens live in `assets/brand/` (TwinLab "2026-12 Geist" pack + OmniteX logos). Use those; the pre-2026-12 logo files and the old README banner were deleted in Phase 24. Product truth: `PRODUCT.md`. Visual design system: `DESIGN.md`.

---

## 2. Tech stack (locked — change requires a conversation, not a commit)

| Layer | Choice |
|---|---|
| Hardware (real) | ESP32 + DHT22 (temp/humidity) + MPU6050 (accel/vibration). Firmware is **ESP-IDF 6.x** (`idf.py`), lives in `firmware/twinlab_node_v1/`. Publishes `temperature`, `humidity`, `accel_x/y/z`, `vibration` on the MQTT contract via a hand-rolled publish-only MQTT-over-TCP client (no esp-mqtt dependency). **Device ID is MAC-derived at boot** (Phase 15) — no per-board `secrets.h` edit; the bench unit currently publishes as `TL-B49244`, flashed and verified live. **No fuel sensor, no CT clamp owned yet** — fuel-theft and load-current stay simulator-only until those parts are bought. |
| Messaging | MQTT via **Mosquitto** |
| Buyer app | Native **Kotlin + Jetpack Compose** (Material 3), `android/`, single Gradle module, package `com.omnitex.twinlab`. Ktor client (REST + WebSocket), kotlinx.serialization, DataStore. Machine list + per-machine detail with **3D digital twins via SceneView 2.2.1 (Filament)**, loading the shared `.glb` models from `assets/models/`. Status comes from the backend verdict (`GET /fleet`, `GET /devices/{id}/health`), never re-derived on the phone. Talks to the backend at `https://api.omnitex.app` (Cloudflare Tunnel) by default; a URL saved in its Settings screen overrides it (LAN fallback `http://<laptop-IP>:8000`). JVM unit tests only. |
| Time-series DB | **InfluxDB 2.7** (sensor readings) |
| Document DB | **MongoDB 7.0** (device registry, thresholds, alerts, sim control) |
| Backend | **FastAPI** (Python) |
| AI — chat | **Groq** `llama-3.3-70b-versatile` (Urdu / Roman Urdu / English) |
| Alerts | **Firebase Cloud Messaging** push to the TwinLab Android app, bilingual (EN + Roman Urdu) + rupee-anchored. Broadcast to every registered device token (`push_tokens` collection); `backend/push.py` + `backend/routers/push.py`. Graceful no-op when `fcm_credentials_file` is unset. Twilio/WhatsApp retired in Phase 14. |
| Frontend | **React + Vite** + **three.js** (3D twins: one scissored WebGL canvas for every twin; models in `frontend/src/twin/models.js`, exported to `.glb` for web + Android by `npm run models`) |
| Sim control | Separate **Vite** mini-app, same FastAPI backend |
| Deploy | Docker Compose (dev) · public URLs `api.omnitex.app` + `twinlab.omnitex.app` via **Cloudflare Tunnel** (`docs/cloudflare-tunnel.md`) |

**AI policy:** Groq is the only LLM. **Gemini is not used** (rate limits). **Isolation Forest stays out of the alert path** — alerting is threshold + fuel-theft rule. It is allowed only inside `backend/engine/` (the FYDP twin + unsupervised engine, Phase 26), which never creates an alert or a push. RUL stays **rule-based** for the app (no trained LSTM); the engine's time-to-F is a labelled trend extrapolation.

**Alert transport:** FCM push only (Phase 14). `firebase-admin` in `requirements.txt`; `FCM_CREDENTIALS_FILE` in `backend/.env` points at the service-account JSON (`backend/fcm-service-account.json`, gitignored). No Twilio — do not reintroduce it.

---

## 3. Run everything (Windows, from repo root `D:\TwinLab`)

First time on a machine: `.venv` and every `node_modules` are gitignored, and the device registry lives in a Docker volume — a fresh clone/Docker has none of it. Create the venv with an explicit Python 3.12 (a bare `python` may be the ESP-IDF one), `pip install -r requirements.txt`, `npm ci` in `frontend/` and `sim-control/`, then `seed_nfl.py` once.

```powershell
docker compose up -d                                   # Mosquitto + InfluxDB + MongoDB
.venv\Scripts\python seed_nfl.py                       # first run only: registers the 5 NFL demo machines (idempotent)
.venv\Scripts\python seed_nk_works.py                  # optional: the NK Engineering Works demo plant for #/plant (idempotent)
.venv\Scripts\python ingestion.py                      # MQTT -> InfluxDB
.venv\Scripts\python simulator.py                      # registry-driven sim publisher
cd backend && ..\.venv\Scripts\uvicorn main:app --reload --host 0.0.0.0 --port 8000
cd frontend && npm run dev                              # dashboard  http://localhost:5173  (#/floor = TV view)
cd frontend && npm run models                           # only after editing src/twin/models.js: rewrites the .glb files
cd sim-control && npm run dev                           # sim control mini-app (Phase D+)
```

> `--host 0.0.0.0` matters once the Android app is in the loop — the phone
> reaches the backend on the laptop's LAN IP, and the app's Settings screen
> must be given `http://<LAN-IP>:8000`, never `localhost`.

| Service | URL | Creds |
|---|---|---|
| Dashboard | http://localhost:5173 | — |
| Sim control | (Vite assigns, e.g. :5174) | — |
| API + Swagger | http://localhost:8000/docs | — |
| InfluxDB UI | http://localhost:8086 | admin / twinlab123 |
| MQTT | localhost:1883 | anonymous |
| MongoDB | localhost:27017 | admin / twinlab123 |

> ESP32 note: `MQTT_HOST` in firmware must be the laptop's **LAN IP**, never `localhost`.

### Firmware — build & flash (`firmware/twinlab_node_v1/`, ESP-IDF 6.x)

```powershell
# from an ESP-IDF shell, cwd firmware\twinlab_node_v1\
idf.py set-target esp32
idf.py build
idf.py -p COM<N> flash monitor
```

Replace `COM<N>` with the port Device Manager assigns on connect. No external components or managed dependencies — I2C/GPIO drivers, WiFi, and lwip sockets are all in-tree; MQTT is a small hand-rolled publish-only client in `main.c` (esp-mqtt isn't populated in every IDF 6.0 install).

`main/secrets.h` is gitignored — copy `main/secrets.h.example` and fill in `WIFI_SSID`, `WIFI_PASSWORD`, `MQTT_HOST` (laptop LAN IP), `MQTT_PORT`, `DEVICE_ID`. `build/`, `sdkconfig`, `sdkconfig.old` are gitignored (machine-generated).

### Android app (`android/`, Kotlin + Compose)

Open `D:\TwinLab\android` in Android Studio → let it generate the Gradle
wrapper + sync (it pulls Gradle 8.9 / AGP 8.7.2 / SDK 35). Run on a device on the
**same LAN as the backend**; first launch shows a Settings screen — enter
`http://<laptop-LAN-IP>:8000`. `gradlew :app:testDebugUnitTest` runs the JVM unit
tests (health status, WS parsing, twin mapping). Push needs a Firebase project:
`android/README.md` has the steps; `android/app/google-services.json` is
gitignored. Everything except live push works without Firebase.

---

## 4. MQTT topic contract (DO NOT CHANGE)

```
twinlab/device/{device_id}/sensor/{sensor_name}
```

Payload (JSON): `{ "value": 24.6, "unit": "C", "ts": 1734000000000 }`
`ts` is **milliseconds**. InfluxDB writes **nanoseconds** — `ingestion.py` multiplies by 1,000,000.

This contract is the seam that makes the system **source-agnostic**: simulator and real ESP32 are just two publishers. Ingestion (`twinlab/#`) and the backend WS bridge (`twinlab/#`) already accept any `device_id`. Never special-case a device by source in ingestion or the WS path.

---

## 5. Coding conventions (carry these forward)

- **Flat scripts stay flat.** `ingestion.py`, `simulator.py`, `test_mqtt.py` are intentionally readable, no classes, no DI. Do not "refactor" them into OOP.
- **Firmware stays flat too.** `.ino` + a handful of `.h`/`.cpp` helper pairs (`Sensors`, `Mqtt`). No C++ class hierarchies, no Arduino "sketch frameworks."
- **Backend = package structure, but simple.** No DI containers, no abstract base classes, no premature patterns.
- **Config via `pydantic-settings`** — typed `Settings` singleton in `backend/config.py`, `.env` in `backend/`. Never hard-code credentials. Never commit `.env`.
- **Logging split:** backend uses the `logging` module with timestamps; flat scripts use bracketed prints (`[MQTT]`, `[OK]`, `[ERROR]`, `[SIM]`).
- **Log-and-continue.** Ingestion and backend must never crash on a bad payload.
- **Async Motor, not PyMongo, in the backend.** The MQTT→WebSocket bridge is a daemon thread using `asyncio.run_coroutine_threadsafe()` — no InfluxDB polling for live data. (The **simulator** is the one exception: it reads Mongo via **pymongo** because it's a sync flat script.)
- **Validate IDs** against `^[\w\-]+$` before any Flux string interpolation.

---

## 6. Things Claude Code should NOT do

- Don't refactor flat Phase-1 scripts into classes / add DI.
- Don't swap locked tech (InfluxDB, Mosquitto, MongoDB, FastAPI, Docker Compose).
- Don't reintroduce **Gemini** or wire **Isolation Forest** into the alert path. (Phase 26 adds it as a separate, read-only engine in `backend/engine/`; keep it there.)
- Don't reintroduce **Twilio / WhatsApp sending** — the alert transport is FCM push (`backend/push.py`) as of Phase 14. `whatsapp.py` is deleted.
- Don't add **role-based alert routing** to the app — v1 broadcasts every alert to every registered token; owner/maintenance/vendor routing is an explicit v2 feature.
- Don't pull the Android app into a multi-module build, add Hilt, or add instrumented/Compose-UI tests — single module, manual `AppContainer` DI, JVM unit tests only.
- Don't add MQTT broker auth yet (anonymous is intentional through the MVP).
- Don't add Kubernetes / Helm / Terraform.
- Don't write a broad test suite. Unit tests are allowed for `backend/engine/` and the simulator feature layer (`tests/`, `pytest`); flat scripts stay untested.
- Don't rename the GitHub repo again — it breaks remotes and links. The product name in code/UI strings is "TwinLab".
- Don't commit `backend/.env` or firmware `main/secrets.h` (both gitignored, both hold credentials).
- Don't change the MQTT topic contract.
- **Don't expand the hardware node's sensor set beyond what `phase-13.md` scopes** (temperature, humidity, accel_x/y/z, and `vibration` — all raw passthrough values). Vibration now has a threshold alert rule and drives run/stop detection for the run-hours meter (Phase 16) — **`VIB_RUNNING_G` and the vibration alert threshold are both uncalibrated placeholders** (no hardware node has ever been mounted on a spinning machine) and need recalibration once one is.
- Don't claim fuel-theft or overload detection works on real hardware. No fuel sensor or CT clamp is owned yet — those rules stay simulator-only until the parts exist.

---

## 7. Phase workflow protocol (FOLLOW EVERY PHASE)

The authoritative rebuild spec is **`phase/MVP_v2_PLAN.md`**. Read it before expanding any phase.

For each phase, in order:

1. **Before writing any code**, create `phase/phase-N.md` with these sections, minimal text:
   - **Goal** — 2–3 lines: what this phase makes and why.
   - **Structure & steps** — files touched/created; ordered, concrete steps.
   - **Start commands** — exact PowerShell commands to run the full stack for this phase (copy-paste ready, in order).
   - **Expected outcome** — the demoable/verifiable end state + acceptance checks.
2. Do the work.
3. **Only after the goal is met**, append a final section to the same file:
   - **✅ Actually achieved** — what shipped, what deviated from plan, what was deferred, gotchas hit.

Rules: do **not** start coding before `phase/phase-N.md` exists. Do **not** mark a phase done before "Actually achieved" is written. One file per phase. Keep prose minimal — this doubles as the build log.

Template:

```markdown
# Phase N — <title>

## Goal
<2–3 lines.>

## Structure & steps
<files + ordered steps>

## Start commands
<exact PowerShell commands, in order, to bring the full stack up for this phase>

## Expected outcome
<verifiable end state + acceptance checks>

---
## ✅ Actually achieved   <!-- after the phase is done -->
<what shipped / deviations / deferrals / gotchas>
```

---

## 8. MVP v2 roadmap (detail in `phase/MVP_v2_PLAN.md`)

History: `phase-1..4` = original build (done). v2 rebuild continues as **phase-5 onward**.

| Phase | File | Scope | Status |
|---|---|---|---|
| A | `phase/phase-5.md` | Registry-driven core + device schema (`source`, `thresholds`, `status`); registry-driven simulator | ✅ |
| B | `phase/phase-6.md` | Generator sensors (`fuel_level`, `load_current`) + threshold alert engine + fuel-theft rule | ✅ |
| C | `phase/phase-7.md` | Twilio WhatsApp on the alert path (sandbox), bilingual + rupee-anchored | ✅ |
| D | `phase/phase-8.md` | Simulator control mini-app + `sim_control` collection | ✅ |
| E | `phase/phase-9.md` | Hardware buffer (ESP32 real sensors, raw passthrough only) + brand string fixes | ⏸ **Deferred for ELXR'26**, then revived — see Phase 13 |
| F | `phase/phase-10.md` | NFL/SCAPM reframe: seed 4 NFL devices, brand-string kill, SIMULATED badge | ✅ |
| G | `phase/phase-11.md` | Three CRM/inventory features: asset registry (warranty/vendor), consumable auto-reorder (`run_hours`), role-based WhatsApp routing | ✅ |
| H | `phase/phase-12.md` | Demo choreography: manual injector buttons + `Demo Reset` + screen-recording backup | ✅ |
| 13 | `phase/phase-13.md` | Hardware node: tested ESP-IDF firmware (MPU6050 + DHT22) merged into the pipeline as `TL-01`, WiFi-STA + MQTT on the locked contract. Supersedes Phase E. | ✅ |
| 14 | `phase/phase-14.md` | Twilio/WhatsApp retired → FCM push. Native Kotlin + Compose Android app (`android/`): asset dashboard, per-asset live detail + digital twin, push alerts. Backend engine unchanged, transport swapped. | ✅ |
| 15 | `phase/phase-15.md` | Device onboarding: MAC-derived hardware device IDs (no more per-board `secrets.h` edit), sensor checkbox picker + discover-unregistered-devices + delete UI. First real hardware flash-and-verify (`TL-B49244`, confirmed live via `mosquitto_sub`). | ✅ |
| 16 | `phase/phase-16.md` | Vibration threshold alert rule (critical severity) + vibration-driven run/stop detection, giving hardware nodes a working run-hours meter for the first time (no CT clamp needed). `VIB_RUNNING_G` and the vibration alert threshold are uncalibrated placeholders pending a real spinning-machine mount. | ✅ |
| 17 | `phase/phase-17.md` | Digital twin visual redesign: flat rounded-rect + oversized fan → isometric 3-face shading, neon status rim, properly-inset 5-blade fan. Ported from a Claude Design mockup into `TwinView.kt`, same `TwinState` contract. Dropped a duplicate "SIGNAL LOST" text (`AssetDetailScreen` already shows it). | ✅ |
| 18 | `phase/phase-18.md` | App-wide theme refresh: shared `TwinLabTopBar` (shadow + tinted icons) across all 4 screens, card-based asset list + alert rows, glow-ring status dots, warmer background. Launcher icon artwork scaled to 80% for breathing room. | ✅ |
| 19 | `phase/phase-19.md` | Twin shake fix: simulator gets a real g-scale `vibration` branch (was publishing ~53 "g" fallback), sim-control Vibration slider, `TwinMapping` shake gain/cap retuned to g-scale. | ⬜ |
| 20 | `phase/phase-20.md` | Shade Card redesign: backend `health.py` is the one status verdict (DANGER / CHECK / OK / NO SIGNAL + fault trend), `/fleet` + `/devices/{id}/health`. Web dashboard and Android app rebuilt around live 3D twins of every machine; status as word + icon + pattern, worst machine first; TV floor view. Design system in `DESIGN.md`, product truth in `PRODUCT.md`. | ✅ |
| 21 | `phase/phase-21.md` | Critique/audit hardening: Android crash on leaving the list (one shared Filament engine) + cold-start deep link, friendly errors with Retry, Shade Card Alerts screen (names, Roman Urdu first), neutral twin paint, live-consistent detail values, `/health` history cache, web dialogs/labels/landmarks, phone-width stage layout. | ✅ |
| 22 | `phase/phase-22.md` | Reliability & performance hardening: Influx/Groq off the event loop + bounded (stdlib date parsing: 7.8x faster heavy queries, 3.8 s stalls -> 40 ms), Firebase init race, MQTT/ingestion/simulator survive a broker restart, WS fan-out with timeouts, Mongo indexes + fail-fast, `/ready`, batched ingestion + clock guard, web polling pauses when hidden + three.js chunk, Android polls only while visible + timeouts + Filament model leak fix. | ⬜ code done; Realme on-device check pending |
| 23 | `phase/phase-23.md` | Dashboard audit fixes: no false "all clear" before alerts load, machine names wrap to two lines instead of the identical "NFL …" cut-off, Add tile fills the odd grid cell, 44 px phone touch targets; cold-storage seed baselines moved mid-band (they flapped OK<->CHECK). | ✅ |
| 24 | `phase/phase-24.md` | Docs refresh + new brand: README / CLAUDE.md / PRODUCT / DESIGN / tunnel guide brought in line with Phases 20-23; TwinLab "2026-12 Geist" + OmniteX logos in `assets/brand/`, old logos and banner deleted. Docs only. | ✅ |
| 25 | `phase/phase-25.md` | Android crash fix: SceneView's `Scene` reuses scrolled-off views whose Filament objects were freed, so scrolling the machine list crashed. `NonReusableScene.kt` (a copy without the reuse flag) fixes it; verified on a realme RMX3830. Phase 22's asset-freeing cleanup removed (it crashes natively in `libgltfio`), so a small per-model leak returns. Native heap growth per screen change found, not fixed. | ⬜ crash fixed; memory growth open |
| 26 | `phase/phase-26.md` | FYDP O3 + O4: per-asset digital twin (expected vibration/temperature at the operating point) + unsupervised engine (features -> Isolation Forest -> health index, P-point, time-to-F) in `backend/engine/`; simulator fault injectors, rig firmware features, web "Twin and health" panel, CWRU benchmark script. Separate from the threshold alert path. | ⬜ code + sim evaluation done; CWRU numbers, live sim E2E and rig flash still pending |
| 27 | `phase/phase-27.md` | Twin console: `#/console/<id>`, one machine at a time for the FYDP defence. Detailed OpenCAD+Blender `.glb` models (`assets/models-detailed/`) with status-tinted parts and sensor pins, measured vs twin-expected per sensor, engine health index / P-point / time-to-failure, simulator fault strip, CWRU benchmark tab, flat dark/light look. Frontend only; no backend change. | ✅ simulator path verified in a browser; real-rig flash check pending |
| 28 | `phase/phase-28.md` | Plant floor: `#/plant[/<plant>]`, a 3D machine hall per plant (detailed models, status tags from `/fleet`, click to open the Phase 27 console), plant picker, worst-first table. New optional `layout {x,z,rot}` on the device registry (the only backend change) and `seed_nk_works.py` for the fictional demo plant NK Engineering Works (8 simulated machines). Flat dark/light look shared with the console. | ✅ simulator path verified in a browser |

Update the Status column (⬜ → ✅) as each phase's "Actually achieved" is written. Use ⏸ for phases explicitly deferred (scope moved elsewhere or postponed to a later cycle).

---

## 9. Team (no equity discussion in repo files)

- **Muhammad Arham Rajput** — sole Founder & CEO of OmniteX. Owns everything: architecture, firmware, backend, Android app, this repo, customers, finance.

Earlier contributors (Wahaj, Kaif, Muskan, Abaan) are **not** the team — don't cite or assign them. Older phase files that name them are history only. No equity promises in any repo file.

---

## 10. GitHub

Remote: `https://github.com/Arhamurrahemeen/TwinLab.git` (formerly `TwinLab-AI`; GitHub redirects the old URL). `main` holds the shipped app (Phases 20-23 merged 2026-12-17).

---

*Last updated: 2026-12-21 (Phase 28 plant floor on `phase-28-plant-floor`, Phase 27 twin console on `phase-27-twin-console`; Phases 20-24 on `main`; Phase 19 file still open, Phase 22 on-device check pending) — docs synced with vault: all incubation tracks closed (none selected), Arham is the sole founder, Phase 16 vibration alert + run-hours is live truth, alerts go only through FCM push to the TwinLab Android app (no Twilio). End-to-end push verified on a physical phone 2026-09-13 (`phase/rd_benchmarks.md`).*
