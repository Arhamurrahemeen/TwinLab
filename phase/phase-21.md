# Phase 21 — UI/UX hardening from the Impeccable critique + audit

## Goal
Fix every P0/P1 from the 2026-12-01 critique and audit (`.impeccable/critique/`, `.impeccable/audit/`):
stop the Android app crashing when leaving the machine list, make errors recoverable, make every number
on a page agree, keep colour for status only, and close the web accessibility and phone-layout gaps.

## Structure & steps
1. **Android crash (P0)** — one Filament `Engine` + `ModelLoader` for the whole app (`MainActivity.kt` `AppRoot`), passed to `AssetListScreen` / `AssetDetailScreen` instead of one per screen.
2. **Errors** — friendly message + Retry, last-known data kept: Android `ui/common/ErrorState.kt` (list, detail, alerts); web detail + fleet error states.
3. **Backend `/devices/{id}/health` latency** — profile and fix the slow path (`backend/routers/fleet.py`).
4. **Trustworthy numbers** — web detail headline takes the live value; no-signal shows "Last reading" + time, muted.
5. **Android Alerts → Shade Card** — flat ruled rows, `StatusChip`, machine names, Roman Urdu first; shared row reused in detail "Recent alerts"; AA-contrast severity ink.
6. **Twin paint** — neutral steel/slate in `frontend/src/twin/models.js`, regenerate `.glb` (`npm run models`) for web + Android.
7. **Web colour** — OK small-chip ink ≥4.5:1, input border ≥3:1, TrendChart reads tokens.
8. **Web a11y** — `<dialog>` modals with linked labels + Esc, ribbon button role, `<main>` + h1, no headings in buttons, h1→h2, `aria-live` verdict.
9. **Web phone width** — stage meta out of the overlay, pins don't collide, plant filter row, 44px targets.
10. **Android** — sensor chips carry the status icon (not a colour dot); Settings gets an Up arrow and current copy.

## Start commands
```powershell
docker compose up -d
.venv\Scripts\python ingestion.py
.venv\Scripts\python simulator.py
cd backend; ..\.venv\Scripts\uvicorn main:app --reload --host 0.0.0.0 --port 8000
cd frontend; npm run models; npm run dev
cloudflared tunnel run
# Android: $env:JAVA_HOME="$env:USERPROFILE\.jdks\jbr-21.0.11"; cd android; .\gradlew :app:installDebug
```

## Expected outcome
- Realme: Alerts bell and a notification deep link open their screens without crashing (crash buffer stays empty).
- Unreachable backend shows a sentence + Retry, never a raw exception.
- Web detail: headline, pin, table and chart show the same value; no-signal values say "Last reading … at HH:MM".
- No twin is painted amber/green/red at rest; only breaching parts glow.
- Detector: no `low-contrast`, no `skipped-heading`; modals close on Esc and trap focus; ribbon chips announce as buttons.
- 390px: pins don't overlap the title; plant filter reachable.

---
## ✅ Actually achieved
- **Android crash fixed (P0).** Root cause: `rememberEngine()` per screen; navigating away destroyed the engine while gltfio still held model instances → native SIGSEGV in `libgltfio` (+ `Calling method on destroyed View`). One engine + model loader now live in `AppRoot`. Verified on the Realme RMX3830 (Android 15): Alerts bell, cold-start and warm notification deep links, Back — crash buffer empty. Side effect: the detail stage stopped rendering black.
- **Cold-start deep link bug** (found while testing): the nav graph was built before DataStore loaded the base URL, so a notification tap on a closed app landed on the list. Nav now waits for the URL.
- **Errors:** `ui/common/ErrorState.kt` (sentence + Retry + Backend settings) on list/detail/alerts; web fleet + detail get Retry. No raw exceptions reach the owner.
- **Backend:** `/devices/{id}/health` was 1–1.6 s (raw 30-min Influx query on every 3 s poll, from every open screen) and >20 s through the tunnel under load. 15 s per-device history cache → ~0.2–0.35 s.
- **Android Alerts** rebuilt as flat ruled rows (`AlertRow.kt`, shared with detail "Recent alerts"): `StatusChip`, machine names, Roman Urdu first. Severity ink `CheckInk` 6.9:1 (amber text was 2.2:1). Sensor chips show the status icon, not a colour dot. Settings: Up arrow, current copy (api.omnitex.app), no ✓/✗ glyphs.
- **Twins** repainted slate/steel (`models.js`), `.glb` regenerated for web + Android: only breaching parts carry red/amber.
- **Web:** detail headline uses the same live value as pins/table/chart (fixes a mismatch introduced by the live-socket change earlier the same day); no-signal column reads "Last reading (HH:MM)", muted; alert-refresh keyed on the newest message (count over a capped window stopped firing). Feed sorted worst first. `--ok-ink` 5.95:1, `--field` 3.0:1, TrendChart check ink matches `--check-ink`. Modals moved to a shared native `<dialog>` (`Modal.jsx`: Esc, focus containment, labels tied to fields, `required` from `*`); threshold inputs labelled. Ribbon chips are real buttons in a `<nav>`; `<main>` + sr-only h1; no headings inside buttons; chart heading h4→h2; `aria-live` verdict; chat log + labelled textarea; selected pin keeps a visible focus ring, `aria-pressed` on pins/rows. Reduced motion no longer freezes a DANGER twin mid-shake.
- **Phone width (390px):** stage title/hint/reset out of the overlay; pins positioned in the pin layer's own box and nudged apart (downward) — no overlap with each other or the title; plant filter is a scrolling row; 44px targets.
- **Detector after:** `frontend/src` clean; fleet page only the two known false positives (live-state dot, CHECK hatch). The `#/machine/*` URL scan still times out (open WebSocket keeps the page busy) — checked by screenshot instead.
- **Deferred (P2/P3, not in this pass):** floor view sizing (worst machine biggest, overflow past ~10), code-splitting the 822 kB bundle, on-demand twin rendering + GPU dispose, a Filament view per Android list row, notification-permission priming, Android dark scheme / window size classes, the empty grey fleet grid cell, DESIGN.md dead paths + PRODUCT.md platform (run `/impeccable doctor`).
- **Gotcha:** on Windows each `.venv\Scripts\python.exe` script shows as two processes (venv launcher + real interpreter, parent/child). That is one instance, not a duplicate; don't kill either half.
