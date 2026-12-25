# iCARE

iCARE — Integrated Community Assistance, Resources & Empowerment — for the
Tri-State River Valley (Mount Vernon 47620 and the nine counties around the
Ohio–Wabash confluence).

This repository is the family version of iCARE, exactly as shared on
November 27, 2026: a read-only November 2026 snapshot — the Franchise of
Grace, Crisis Watch method, Good News, all 61 Beacons of Light with the
interactive map, 22-town coverage, 12 business impact analyses, Grants &
Funding, Help & Services (911 / 988 / 211), county briefs, the Historical
Evidence Library, and the Document Center. Background song: “Oak Grove
Mercy” by Anthony Tucker, used with his permission — it is his song. No
lyrics are displayed on the page.

The live daily scan and saved entries stay in the personal iCARE only;
nothing here collects or saves anything.

## View it

GitHub Pages serves `index.html` from the `main` branch root:
https://atphobia22.github.io/I-CARE/

## Run it locally

Any static server works, for example:

```sh
python3 -m http.server 8000
```

Then open http://localhost:8000/

## Files

- `index.html` — the whole page, exactly as shared
- `assets/hero.webp` — hero image
- `assets/beacons-map.png` — static fallback map of the 61 beacons
- `assets/hatch-maps.css`, `assets/hatch-maps.js`, `assets/map_helpers.js` — interactive map
- `assets/oak-grove-mercy.mp3` — “Oak Grove Mercy” by Anthony Tucker
- `.nojekyll` — serve `assets/` exactly as-is on GitHub Pages

## If a detail matters

Hours, eligibility, or a phone number: call 211 or the organization to
confirm before you go. Emergency 911 · Crisis help 988 · Local help 211.

## Full app (backend)

The wired version of iCARE — a FastAPI backend + the same frontend with
live Directory and Live sections — lives in this repo alongside the
static Pages site above. It does **not** change the Pages site: the root
`index.html` stays exactly as shared, and GitHub Pages keeps serving it.

- Backend: `backend/` (FastAPI + SQLAlchemy, SQLite by default, Postgres via `DATABASE_URL`)
- Frontend served by the backend: `frontend/` (the family page, extended with Directory + Live sections wired to `/api`, plus the national `usa.html` public data portal)
- Seed data: `data/seed/` — 61 beacons, 22 towns, 12 businesses, 17 grants, 9 counties, 6 cases, 7 proposals, 216 directory rows (202 verified / 14 unverified, flagged as such)
- Runbook: `docs/FULL-APP-README.md` (full setup, migrations, seed, tests, Docker, verify-live checklist) and `BUILD_REPORT.md` for the build, tests, and verification
- Lighthouse Test API: `GET /api/lighthouse/assessments` returns the five named dimensions, separate Lighthouse score, net verdict, state, source vintage, and explicit historical/incomplete status.
- Research ledger API: `GET /api/usa/research/ledger` exposes canonical source IDs, the 50-state progress matrix, candidate locations, dated funding leads, and audit events.
- Durable research ledger: `data/registry/source-ledger.json` stores canonical source IDs, 50-state coverage statuses, duplicate-prevention rules, entity discovery candidates, and append-only audit events; restart instructions are in `docs/PROJECT-STATE.md`.
- National APIs: `/api/usa/states`, `/api/usa/counties?state_fips=18`, `/api/usa/funding/search`, `/api/usa/sources`, and `/api/usa/state/IN/package`
- State packages: `data/states/` — Indiana (92 counties), Illinois (102), Kentucky (120), Ohio (88), Michigan (83), and Wisconsin (72), and Minnesota (87), and Iowa (99) are published with Census GEOIDs and official source catalogs; the remaining 42 states are added through one state-specific branch per state and merged to `main`
- Auto-refresh: `.github/workflows/usa-source-refresh.yml` validates live Census TIGERweb and Grants.gov APIs daily and refreshes published state county snapshots from official Census pages
- Run it: `docker compose up` or `alembic upgrade head && python scripts/seed.py && uvicorn backend.app.main:app` — open `/usa.html` on the backend host; see `docs/` for full setup, health checks, and backup procedure

The backend cannot run on GitHub Pages (static-only); it runs locally
or on a Docker host. The `/usa.html` portal requires that backend host and
is not available from the static GitHub Pages deployment until a backend
hosting origin is provisioned and configured.
