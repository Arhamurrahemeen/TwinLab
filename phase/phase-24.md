# Phase 24 — Docs refresh + new TwinLab / OmniteX logos

## Goal
Bring the README, CLAUDE.md and the other docs back in line with the repo as it is after Phases 20-23, and
replace the old logo set with the new brand: TwinLab "2026-12 Geist" and the current OmniteX logo set.
Docs and brand assets only: no app code, no backend, no firmware.

## Structure & steps
1. **Brand assets.** Add `assets/brand/twinlab/` (svg + png + `twinlab-tokens.json`, from the 2026-12 Geist
   pack) and `assets/brand/omnitex/` (logo, wordmark light/dark, app icon). Remove the old logos
   (`assets/TwinLab_*.png`, `assets/OmniteX_*.png`) and the old README banner (`assets/banner.*`).
2. **README.md.** New logo header (light/dark `<picture>`), fix `D:\TwinLab_v2` paths, add first-time setup
   (venv on Python 3.12, `npm ci`, `seed_nfl.py`), roadmap through Phase 23, repo table, OmniteX footer logo.
3. **CLAUDE.md.** Paths, "currently past Phase 22", roadmap statuses, run commands (seed step), brand pointer,
   remote name, last-updated line.
4. **Other docs.** `PRODUCT.md` + `DESIGN.md` (logo assets and brand colours), `android/README.md` and
   `firmware/twinlab_node_v1/README.md` (stale paths), `docs/cloudflare-tunnel.md` (machine-independent paths +
   "new machine / lost credentials" recovery, learned the hard way on 2026-12-16).
5. Leave phase history (`phase/phase-*.md`) and `brag-output/` as written: they are build logs.

## Start commands
```powershell
docker compose up -d
.venv\Scripts\python seed_nfl.py        # first run only: registers the 5 NFL demo machines
.venv\Scripts\python ingestion.py
.venv\Scripts\python simulator.py
cd backend; ..\.venv\Scripts\uvicorn main:app --reload --host 0.0.0.0 --port 8000
cd frontend; npm run dev
```

## Expected outcome
- `README.md` renders on GitHub with the new logo (light and dark), no broken image links.
- No tracked file references a deleted logo path; `git grep` for the old filenames finds only phase history.
- No doc outside `phase/` mentions `D:\TwinLab_v2` or `C:\Users\Arham`.
- CLAUDE.md roadmap matches the phase files' real status.

---
## ✅ Actually achieved
Docs and brand assets only; no app, backend or firmware code changed.

**Brand**
- New logos copied into the repo: `assets/brand/twinlab/` (the 2026-12 Geist pack: 13 SVG + 13 PNG + `twinlab-tokens.json`) and `assets/brand/omnitex/` (logo, wordmark light/dark, app icon: SVG + PNG). Source: the `OmniteX/Theme` brand folder.
- Deleted the old logos (`assets/TwinLab_*.png`, `assets/OmniteX_*.png`, 7 files) and the old README banner (`assets/banner.svg/.png`). `folder-map.*` (the stack diagram) and `OmniteX_Brand_Guidelines_v1.docx` were kept; `PRODUCT.md` now says the docx predates the new logo and the tokens file wins.
- README header and footer are plain `<img>` tags pointing at two pre-rendered PNG cards in `assets/brand/readme/` (logo on an off-white rounded card, readable on both GitHub themes). A first version used `<picture>` with light/dark SVGs; it rendered on github.com, but a previewer that drops `<picture>` or SVG showed no logo, so it was replaced. Checked on the live page in light and dark.

**Docs fixed**
- `README.md`: new logo header + footer, removed the "Pro · Edu" wordmark block (Edu is parked), Phase badge, `D:\TwinLab_v2` paths, first-time setup (venv on an explicit Python 3.12, `npm ci`, `seed_nfl.py`), "empty dashboard" and "all grey" notes, roadmap through Phase 24 (Phase 22 shown as code-done / on-device check pending), repo table (`seed_nfl.py`, `assets/brand/`, `PRODUCT.md`, `DESIGN.md`).
- `CLAUDE.md`: paths, "past Phase 23", app default `https://api.omnitex.app`, Cloudflare Tunnel in the stack, first-time-machine note and seed step, brand pointer, real remote name (`TwinLab`, not `TwinLab-AI`), roadmap rows 23-24, last-updated line.
- `PRODUCT.md` / `DESIGN.md`: new logo locations and brand tokens (Twin `#12324F`, Lab `#0F8C8C`, Geist); both say the apps still draw the legacy navy/teal wordmark until migrated.
- `docs/cloudflare-tunnel.md`: machine-independent paths, a tested service path-rewrite snippet, the `error code: 1010` row, and a new section 4 on rebuilding credentials on a new machine without touching DNS.
- `frontend/README.md`, `sim-control/README.md`: replaced the untouched Vite template text with real ones (claims checked against the source; caught and fixed one wrong claim about `/sim/reset`).
- `android/README.md`, `firmware/twinlab_node_v1/README.md`: stale `D:\TwinLab_v2` paths.

**Verified:** 52 local links/images in the live docs all resolve; no tracked file references a deleted logo except two history lines; no `TwinLab_v2` / `C:\Users\Arham` left outside phase history.

**Deferred / not done**
- The apps themselves (Android launcher icon and wordmark, web `.wm` wordmark and favicon, the promo videos in `brag-output/`) still use the old identity; swapping them is a separate phase.
- The 2026-12 tokens use teal for "healthy"; `DESIGN.md` keeps green for OK. That conflict needs a decision before the apps adopt the new colours.
- `phase/*` history and `brag-output/brag-plan.md` were left as written (they still name the old logo file).
- Phase 19 is still open and Phase 22's on-device check is still pending.
