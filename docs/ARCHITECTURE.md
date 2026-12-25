# Architecture

## What this is

One process serves everything: the FastAPI backend (`backend/app/`) and
the static family-version frontend (`frontend/`) mounted at `/`. The
frontend's Directories and Live sections call `/api` same-origin
(`frontend/js/config.js` leaves `ICARE_API` empty). There is no separate
frontend server, no build step for the frontend, and no cloud service in
the path.

```
                ┌────────────────────────────────────────────┐
                │  uvicorn  backend.app.main:app  :8000      │
                │                                            │
                │  /            -> frontend/ (StaticFiles)   │
                │  /api/*       -> routers                    │
                │  /health /ready /metrics                   │
                └──────┬───────────────────────┬─────────────┘
                       │ SQLAlchemy            │ httpx (allowlisted)
                       ▼                       ▼
              SQLite (icare.db)        api.weather.gov
              via Alembic 0001          waterservices.usgs.gov
                                        forecast.weather.gov
```

## Layout

| Path | Contents |
| --- | --- |
| `backend/app/main.py` | App factory, CORS, request-id/logging middleware, error envelope, static mount, `/metrics` |
| `backend/app/config.py` | `Settings` (pydantic-settings, `.env`); fails fast on bad `DATABASE_URL`/`CORS_ORIGINS`; no default secret |
| `backend/app/db.py` | Engine/session; SQLite by default, `DATABASE_URL` override |
| `backend/app/models.py` | 8 tables: beacons, directories, towns, counties, grants, businesses, cases, proposals |
| `backend/app/schemas.py` | Pydantic response models incl. `ThinnestOut` |
| `backend/app/routers/` | `health` (`/health`, `/ready`), `beacons`, `directories`, `reference`, `live`, `admin`, and `usa` (live Census geography, Grants.gov search, state-package API) |
| `backend/app/services/live.py` | USGS + NWS clients, TTL cache, per-source failure isolation, upstream counters |
| `backend/app/services/state_packages.py` | Strict state-package loader; validates state FIPS, county GEOIDs, record counts, and official source URLs |
| `scripts/refresh_state_packages.py` | Daily Census TIGERweb state-county refresh worker; commits only validated changes to published state packages |
| `backend/alembic/` | Migration `0001_initial` (all 8 tables) |
| `scripts/seed.py` | Idempotent upsert from `data/seed/*.json` |
| `scripts/validate-seed.py` | Seed validator (exit 0 = PASS) |
| `data/seed/` | 9 JSON files + `MANIFEST.json` (counts, validation record) |
| `data/states/` | State-by-state reference packages; currently Indiana (92), Illinois (102), Kentucky (120), Ohio (88), Michigan (83), and Wisconsin (72), and Minnesota (87), and Iowa (99) county GEOIDs with Census vintage and official state/federal source catalogs |
| `frontend/` | Family-version `index.html` plus the same-origin `usa.html` public data portal and `js/usa.js`; existing directories/live modules remain in place |
| `tests/` | API (mocked live), seed data, frontend smoke, gauge labels |
| `Dockerfile`, `docker-compose.yml` | Multi-stage image, named volume `icare-data` |
| `.github/workflows/ci.yml` | ruff, mypy, validate-seed, pytest, secret scan, docker build |
| `.github/workflows/usa-source-refresh.yml` | Daily Census state-package refresh, source health checks, validation, and commit of changed official county data |

## Data model

Eight SQLAlchemy tables (Alembic `0001_initial`). There is deliberately
**no table for thinnest-coverage towns**: `GET /api/coverage/thinnest`
reads `data/seed/thinnest.json` at request time (4 rows, ranked by
nearest-beacon distance). It is a derived ranking, not data the API
writes to; `/api/proposals` covers the franchise proposals for those
towns. The endpoint also appears in `/api/sources` with its file count.

Seed provenance: every wrapped seed file carries
`{source: "iCARE family version index.html, November 2026 snapshot",
as_of: "2026-11", source_url: null}`. `directories.json` is a bare list
(no wrapper) — its provenance is the same snapshot, recorded in
`MANIFEST.json`.

## Live-data design

- **Allowlist only.** The backend fetches exactly three hosts:
  `api.weather.gov`, `waterservices.usgs.gov`, `forecast.weather.gov`.
  The NWS forecast URL returned by the points endpoint is checked to
  start with `https://api.weather.gov/` before it is followed. There is
  no open proxy and no other fetch.
- **Degrade, never fake.** A USGS/NWS failure returns HTTP 200 with
  `"status": "degraded"` (weather) or per-gauge `degraded` entries
  (river). Nothing is invented; a missing stage is `null`.
- **Failure isolation + cache.** River falls back from USGS IV to USGS
  DV; weather has no stage fallback (NWS publishes no river stages).
  Responses are cached 10 minutes (`LIVE_CACHE_TTL_SECONDS`, default
  600). `POST /api/admin/refresh` (token-gated) clears the caches.
- **River gauges.** Five USGS stations. Labels are the station's own
  name/river; towns without a gauge are served by their nearest gauge
  (Henderson → New Harmony 03378500, 36 ft; Mount Vernon → Mt Carmel
  03377500, 35 ft). J.T. Meyers (37 ft) has no USGS IV site and is not
  a gauge. See `docs/` note in README and `tests/test_live_labels.py`.
- **Frontend contract.** `frontend/js/live.js` renders `g.name` /
  `g.site_id` / `g.as_of` — the backend emits those as aliases of
  `label` / `site` / `observed_at`, plus `nearest_gauge_for`, `note`,
  and a top-level `gauge_note`. The JS also renders `gauge_note` under
  the river grid.

## Request handling

- Request-id middleware (`X-Request-Id` echoed, else generated) with
  one JSON log line per request (method, path, status, ms, request id).
- Error envelope everywhere: `{"error": {"code", "message"}}`
  (`not_found`, `http_error`, `internal_error`, `invalid_town`,
  `unauthorized`, `admin_disabled`).
- CORS: `allow_origins` from settings only, `allow_credentials=False`,
  methods GET/POST only.
- Pagination: `limit` 1–100 (default 50), `offset >= 0`, everywhere.

## Deployment shape

- **Local/dev:** venv + uvicorn (see README).
- **Docker:** multi-stage `python:3.12-slim`, non-root `icare` user,
  `/data/icare.db` on the named volume `icare-data`, `HEALTHCHECK` on
  `/health`, entrypoint `alembic upgrade head && seed && uvicorn`.
  No secrets in the image; `ADMIN_TOKEN` arrives via `.env` only.
- **What does not exist:** no Postgres in the default path (supported
  via `DATABASE_URL` if ever needed), no Redis, no object storage, no
  AWS, no CDN, no background worker. The live scan (daily news scoring)
  is not part of this app.

## Local-VM networking note

This dev VM has no bridge networking: `dockerd` only runs with
`dockerd --iptables=false --ip6tables=false --bridge=none` and
containers can only use `--network host` (see `~/TOOLS.md`). The
shipped `docker-compose.yml` uses normal port mapping and is correct
for any normal host. On this VM only, verify with a host-network
override (`docker compose -f docker-compose.yml -f
docker-compose.hostnet.yml up` or `docker run --network host`).
Do NOT bake the host-network workaround into the shipped compose file:
host networking removes container network isolation and is wrong as a
default. The override file is intentionally not shipped — create it
locally when verifying on this VM:

```yaml
# docker-compose.hostnet.yml — LOCAL VM VERIFICATION ONLY, do not commit
services:
  api:
    network_mode: host
    ports: []   # port mapping is meaningless under host networking
```
