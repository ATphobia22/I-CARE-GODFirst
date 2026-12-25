# iCARE — Full App (backend + frontend)

A FastAPI + SQLite backend for the iCARE community directory and live
river/weather/help data, serving the family-version frontend from the same
process. Data is a November 2026 snapshot (61 beacons, 216 directory rows
— 202 verified / 14 unverified) plus live USGS river stages and NWS
weather fetched on demand. No AWS, no tracking, no analytics.

> **Static Pages cannot run this backend.** GitHub Pages serves static
> files only. The Pages site (ATphobia22/I-CARE) keeps serving its root
> `index.html`; this backend runs separately — locally, on a small server,
> or in Docker (see [Deploy](#deploy)). See
> `docs/MERGE-INTO-I-CARE.md` for how the two repos relate.

## Quick start (local)

```bash
python3.12 -m venv /tmp/icare-venv
/tmp/icare-venv/bin/pip install -r requirements.txt

cp .env.example .env        # placeholders only — never put real secrets here
# Edit .env only if you need ADMIN_TOKEN (enables /api/admin/*) or a
# different DATABASE_URL. Default DB is sqlite:///./icare.db (gitignored).

# Migrate + seed (idempotent upsert; safe to re-run)
/tmp/icare-venv/bin/alembic upgrade head
/tmp/icare-venv/bin/python scripts/seed.py

# Serve (frontend at /, API under /api)
/tmp/icare-venv/bin/uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000 — the Directories and Live sections fetch
from `/api` on the same origin.

## Migrations

Alembic lives in `backend/alembic/` (migration `0001_initial`). The
migration reads `DATABASE_URL` from the app settings (env / `.env`),
overriding `alembic.ini`.

```bash
alembic upgrade head            # apply
alembic downgrade -1            # roll one migration back (see Rollback)
alembic revision -m "message"   # new migration (autogenerate is off on purpose)
```

## Seed

```bash
python scripts/seed.py [--db sqlite:///./icare.db] [--seed-dir data/seed]
```

Reads `data/seed/*.json`, upserts by natural key, and validates counts,
beacon coordinates, and URLs. It **never** marks an unverified directory
verified: a row counts as verified only when `status == "verified"` AND
`verified_on` is set. Re-running is safe (idempotent).

Validate the seed files without touching the DB:

```bash
python scripts/validate-seed.py   # exit 0 = PASS
```

## Tests

```bash
ruff check .                 # lint
mypy backend                 # type check
python -m pytest tests/ -q   # 30 tests: API (11, mocked live upstreams),
                             # seed data (9), frontend smoke (4),
                             # river-gauge labels (6)
```

CI (`.github/workflows/ci.yml`) runs all of the above plus a secret scan
and a `docker build` on every push/PR. It does **not** deploy to Pages.

## Docker

```bash
docker compose up -d --build
curl http://127.0.0.1:8000/health
docker compose logs -f api
docker compose down          # data survives in the icare-data volume
```

The image is multi-stage (`python:3.12-slim`), runs as non-root user
`icare`, and the container entrypoint runs `alembic upgrade head`,
seeds idempotently, then serves uvicorn on port 8000. SQLite lives at
`/data/icare.db` on the named volume `icare-data`.

> **Local-VM note (this dev VM only):** the VM has no bridge networking.
> `dockerd` must be started as
> `dockerd --iptables=false --ip6tables=false --bridge=none`, and
> containers can only use `--network host`. For local verification on
> this VM, run the stack with host networking, e.g.
> `docker compose -f docker-compose.yml -f docker-compose.hostnet.yml up`
> — or `docker run --network host`. The host-network override is a
> **local verification workaround only** and is deliberately NOT part of
> the shipped `docker-compose.yml`. See `docs/ARCHITECTURE.md`.

## Verify live (curl checklist)

With the server running:

```bash
curl -s http://127.0.0.1:8000/health
# {"status":"ok","service":"icare-api","version":"0.1.0"}

curl -s http://127.0.0.1:8000/ready
# {"status":"ready","database":"ok","counts":{"beacons":61,...}}

curl -s "http://127.0.0.1:8000/api/beacons?limit=2" | head -c 400
curl -s "http://127.0.0.1:8000/api/directories?county=Posey&limit=2" | head -c 400
curl -s "http://127.0.0.1:8000/api/coverage/thinnest"
# 4 towns: Enfield 9.3, Crossville 7.1, Equality 6.5, Uniontown 6.4 mi

curl -s http://127.0.0.1:8000/api/live/river
# gauges[].status is "ok" when USGS answers, "degraded" when it does not —
# degraded is HTTP 200 with per-gauge entries, never a 500.
curl -s "http://127.0.0.1:8000/api/live/weather?lat=37.936&lon=-87.898"
# {"status":"ok","periods":[...]} or {"status":"degraded","periods":[]}

curl -s http://127.0.0.1:8000/ | grep -o 'id="directories"'
curl -s http://127.0.0.1:8000/ | grep -o 'id="live"'
```

Live endpoints degrade honestly: if USGS or NWS is unreachable the API
still returns 200 with `"status": "degraded"` and empty/partial data.
Check `/metrics` for `live_upstream` ok/fail counters and last statuses.

## Deploy

Any small host that can run Docker (or Python 3.12 + uvicorn behind a
reverse proxy) works. There is no cloud-provider dependency and no
managed service in the path.

1. Copy the repo (excluding `*.db`, `.env`) to the host.
2. `cp .env.example .env` and set a long random `ADMIN_TOKEN` if admin
   endpoints are needed; leave it unset otherwise (admin returns 503).
3. `docker compose up -d --build` (or the venv path above + a process
   manager such as systemd).
4. Put a reverse proxy (nginx/Caddy) in front with TLS; allow only the
   proxy to reach port 8000. Set `CORS_ORIGINS` to the public origin.
5. Back up `/data/icare.db` — see `docs/BACKUP.md`.

## Rollback

- **App code:** redeploy the previous image / checkout (`docker compose
  down && docker compose up -d` with the previous tag, or `git checkout`
  the previous commit and restart uvicorn). The DB file is untouched by
  a code rollback.
- **Bad migration:** `alembic downgrade -1` (or to the previous revision)
  **before** redeploying the old code. Never downgrade past a migration
  whose data change cannot be undone without a backup — restore from
  backup instead (see `docs/BACKUP.md`).
- **Bad seed:** seed is an upsert; re-run `scripts/seed.py` from the
  previous `data/seed/` snapshot. Seed never deletes rows, so a bad seed
  cannot wipe the DB — but it also cannot remove rows the old seed added.
  If rows must be removed, restore the DB file from backup.

## API at a glance

| Endpoint | Notes |
| --- | --- |
| `GET /health` | `{"status":"ok",...}` — no DB touch |
| `GET /ready` | DB ping + per-table counts |
| `GET /metrics` | request/error counters, live-upstream stats |
| `GET /api/lighthouse/assessments` | Historical five-dimension public-offer assessments, separate Lighthouse score, net verdict, jurisdiction, and explicit unverified/incomplete status |
| `GET /api/beacons` | `q, county, category, limit, offset` |
| `GET /api/beacons/{id}` | 404 envelope when missing |
| `GET /api/directories` | `q, county, verified, verified_only, in_icare, ...` + facets |
| `GET /api/towns\|counties\|grants\|businesses\|cases\|proposals` | paged reference data |
| `GET /api/coverage/thinnest` | 4 thinnest towns, read from seed JSON (no table) |
| `GET /api/sources` | provenance + counts per dataset |
| `GET /api/live/river[?town=]` | USGS stages; 200 + degraded entries on failure |
| `GET /api/live/weather?lat&lon` | NWS forecast; 200 + degraded payload on failure |
| `GET /api/live/help` | 211 + Posey EMA link-outs (no proxy) |
| `POST /api/admin/refresh` | `X-Admin-Token` header; clears live caches |

Errors use the envelope `{"error": {"code", "message"}}`.

## Flood-gauge mapping (read this before trusting a river number)

Gauges are labelled by their **own USGS station name and river**. Two
towns have no gauge of their own and are served by their **nearest**
gauge — the API says so in every response (`gauge_note` + per-gauge
`nearest_gauge_for` / `note`):

- Henderson (flood stage 36 ft) → **New Harmony gauge**, USGS 03378500
- Mount Vernon (flood stage 35 ft) → **Mt Carmel gauge**, USGS 03377500
- **J.T. Meyers** (flood stage 37 ft) has **no USGS IV site** and is not
  a gauge in this API.

## Known limits

- Static Pages cannot run this backend (see top of this file).
- "Live" here means NWS weather + USGS river stages + 211 link-outs.
  There is **no news scan** in this app; the daily news scan lives in
  the personal iCARE only.
- 14 of 216 directory rows are **unverified** and stay flagged as such
  in the API and UI — call 211 or the organization to confirm.
- Live data is cached 10 minutes (`LIVE_CACHE_TTL_SECONDS`); gauges
  report `degraded`, never invented, when USGS/NWS is unreachable.
