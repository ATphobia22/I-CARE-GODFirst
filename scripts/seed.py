#!/usr/bin/env python3
"""Seed the iCARE database from ~/workspace/i-care-full-app/data/seed/*.json.

Expected files (all required; a missing file exits non-zero listing it):
  beacons.json, directories.json, towns.json, counties.json, grants.json,
  businesses.json, cases.json, proposals.json

Each file is a JSON list (or {"items": [...]}) of row dicts. Field names
follow backend/app/models.py; beacons also accept the compact keys used by
the existing-beacons research export (n/c/a/p/co/lat/lng/ph/w/d).

Rules:
- Idempotent upsert by natural key: name+town for beacons/directories,
  name for grants/businesses/cases, name+state for towns, county+state
  for counties, town+concept for proposals.
- Validates counts, beacon coordinates (-90..90 / -180..180), and URLs
  (must start with http:// or https:// when present).
- NEVER marks an unverified directory as verified: a directory row is
  verified only when status == "verified" AND verified_on is set; any
  other row is stored unverified regardless of what the file claims.

Usage:  python scripts/seed.py [--db sqlite:///./icare.db] [--seed-dir data/seed]
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from urllib.parse import urlparse

from sqlalchemy import text

# Allow running from the repo root without an installed package.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend.app import db as dbmod  # noqa: E402
from backend.app.db import Base, SessionLocal  # noqa: E402
from backend.app.models import (  # noqa: E402
    Beacon,
    Business,
    Case,
    County,
    Directory,
    Grant,
    Proposal,
    Town,
)

REQUIRED_FILES = [
    "beacons.json",
    "directories.json",
    "towns.json",
    "counties.json",
    "grants.json",
    "businesses.json",
    "cases.json",
    "proposals.json",
]

# Compact beacon keys (research export) -> model field.
BEACON_ALIASES = {
    "n": "name",
    "c": "category",
    "a": "address",
    "p": "town_state_zip",  # "Mt Vernon, IN 47620" — split below
    "co": "county",
    "lat": "lat",
    "lng": "lng",
    "ph": "phone",
    "w": "website",
    "d": "description",
}


def load_rows(path: Path) -> list[dict]:
    """Return the row list. Accepts a bare list, {"items": [...]},
    or the Data Engineer format {"provenance": {...}, "count": N, "rows": [...]}."""
    data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data, dict):
        data = data.get("items") or data.get("rows") or []
    if not isinstance(data, list):
        raise ValueError(f"{path.name}: expected a JSON list or {{'items'/'rows': [...]}}")
    return data


def load_provenance(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (ValueError, OSError):
        return {}
    if isinstance(data, dict):
        return data.get("provenance") or {}
    return {}


def _check_url(value: str | None, where: str) -> None:
    if value in (None, ""):
        return
    parsed = urlparse(value)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValueError(f"{where}: bad URL {value!r} (must start with http:// or https://)")


def _check_coords(lat: object, lng: object, where: str) -> None:
    if lat is None and lng is None:
        return
    if lat is None or lng is None:
        raise ValueError(f"{where}: lat and lng must be set together")
    if not (-90 <= float(lat) <= 90):
        raise ValueError(f"{where}: lat {lat} out of range")
    if not (-180 <= float(lng) <= 180):
        raise ValueError(f"{where}: lng {lng} out of range")


def _norm_beacon(row: dict, where: str) -> dict:
    if any(k in row for k in BEACON_ALIASES):
        out: dict = {}
        for key, value in row.items():
            field = BEACON_ALIASES.get(key, key)
            if field == "town_state_zip" and isinstance(value, str):
                parts = [p.strip() for p in value.split(",")]
                out["town"] = parts[0] if parts else None
                if len(parts) > 1:
                    out["state"] = parts[1].split()[0] if parts[1].split() else None
                    out["zip"] = parts[1].split()[1] if len(parts[1].split()) > 1 else None
                if len(parts) > 2:
                    out["zip"] = parts[2]
            else:
                out[field] = value
        row = out
    if not row.get("name"):
        raise ValueError(f"{where}: beacon missing 'name'")
    _check_coords(row.get("lat"), row.get("lng"), where)
    _check_url(row.get("website"), where)
    out = {
        k: row.get(k)
        for k in (
            "name",
            "category",
            "address",
            "town",
            "state",
            "zip",
            "county",
            "lat",
            "lng",
            "phone",
            "website",
            "description",
            "as_of",
        )
    }
    # Booleans must never be None (column is NOT NULL); seed files omit it.
    out["verified"] = bool(row.get("verified", False))
    return out


def _norm_directory(row: dict, where: str) -> dict:
    if not row.get("name"):
        raise ValueError(f"{where}: directory missing 'name'")
    for field in ("website", "source_url"):
        _check_url(row.get(field), where)
    # REFUSAL RULE: only status == "verified" WITH a verified_on date counts.
    verified = (row.get("status") or "").lower() == "verified" and bool(row.get("verified_on"))
    if row.get("verified") and not verified:
        print(
            f"  WARNING {where}: row claims verified but status/verified_on do not "
            "support it — storing as UNVERIFIED",
            file=sys.stderr,
        )
    out = {
        k: row.get(k)
        for k in (
            "name",
            "category",
            "subcategory",
            "county",
            "state",
            "town",
            "address",
            "phone",
            "website",
            "source_name",
            "source_url",
            "status",
            "verified_on",
            "in_icare_already",
            "notes",
        )
    }
    out["in_icare_already"] = bool(row.get("in_icare_already", False))
    # Store the derived truth: a row that is not verified must never carry a
    # verified_on date that could make the API report it verified.
    if not verified:
        out["verified_on"] = None
    return out


def _as_json(value: object) -> str | None:
    if value is None:
        return None
    if isinstance(value, str):
        return value
    return json.dumps(value)


def main() -> int:
    parser = argparse.ArgumentParser(description="Seed the iCARE database.")
    parser.add_argument("--db", default=None, help="SQLAlchemy URL (overrides DATABASE_URL env)")
    parser.add_argument("--seed-dir", default=None, help="Directory holding the *.json seed files")
    args = parser.parse_args()

    root = Path(__file__).resolve().parents[1]
    seed_dir = Path(args.seed_dir) if args.seed_dir else root / "data" / "seed"
    if args.db:
        import os

        os.environ["DATABASE_URL"] = args.db
        # Rebuild the engine against the requested URL.
        dbmod.engine.dispose()
        dbmod.engine = dbmod._make_engine(args.db)
        dbmod.SessionLocal.configure(bind=dbmod.engine)

    engine = dbmod.engine

    missing = [f for f in REQUIRED_FILES if not (seed_dir / f).is_file()]
    if missing:
        print(f"ERROR: missing seed file(s) in {seed_dir}: {', '.join(missing)}", file=sys.stderr)
        print(f"Expected files: {', '.join(REQUIRED_FILES)}", file=sys.stderr)
        return 2

    Base.metadata.create_all(bind=engine)
    session = SessionLocal()
    counts: dict[str, int] = {}
    try:
        # --- beacons (upsert name+town) ---
        rows = load_rows(seed_dir / "beacons.json")
        prov_as_of = load_provenance(seed_dir / "beacons.json").get("as_of")
        for i, raw in enumerate(rows):
            row = _norm_beacon(raw, f"beacons.json[{i}]")
            if not row.get("as_of"):
                row["as_of"] = prov_as_of
            existing = (
                session.query(Beacon).filter_by(name=row["name"], town=row.get("town")).first()
            )
            if existing:
                for k, v in row.items():
                    setattr(existing, k, v)
            else:
                session.add(Beacon(**row))
        counts["beacons"] = len(rows)

        # --- directories (upsert name+town) ---
        rows = load_rows(seed_dir / "directories.json")
        for i, raw in enumerate(rows):
            row = _norm_directory(raw, f"directories.json[{i}]")
            existing = (
                session.query(Directory).filter_by(name=row["name"], town=row.get("town")).first()
            )
            if existing:
                for k, v in row.items():
                    setattr(existing, k, v)
            else:
                session.add(Directory(**row))
        counts["directories"] = len(rows)

        # --- towns (upsert name+state) ---
        rows = load_rows(seed_dir / "towns.json")
        for i, raw in enumerate(rows):
            if not raw.get("name") or not raw.get("state"):
                raise ValueError(f"towns.json[{i}]: missing name/state")
            existing = session.query(Town).filter_by(name=raw["name"], state=raw["state"]).first()
            vals = {k: raw.get(k) for k in ("name", "state", "county", "nearest_beacon_miles")}
            # Seed uses beacons_within_10_miles (count); within10 is derived.
            if raw.get("within10") is not None:
                vals["within10"] = bool(raw["within10"])
            else:
                vals["within10"] = (raw.get("beacons_within_10_miles") or 0) > 0
            if existing:
                for k, v in vals.items():
                    setattr(existing, k, v)
            else:
                session.add(Town(**vals))
        counts["towns"] = len(rows)

        # --- counties (upsert county+state) ---
        rows = load_rows(seed_dir / "counties.json")
        for i, raw in enumerate(rows):
            if not raw.get("county") or not raw.get("state"):
                raise ValueError(f"counties.json[{i}]: missing county/state")
            _check_url(raw.get("url"), f"counties.json[{i}]")
            existing = (
                session.query(County).filter_by(county=raw["county"], state=raw["state"]).first()
            )
            vals = {
                "county": raw["county"],
                "state": raw["state"],
                "seat": raw.get("seat"),
                "url": raw.get("url") or raw.get("website"),
                "hazard": raw.get("hazard"),
                "doing_json": _as_json(
                    raw.get("doing") if "doing" in raw else raw.get("doing_json")
                ),
                "needs_json": _as_json(
                    raw.get("needs") if "needs" in raw else raw.get("needs_json")
                ),
            }
            if existing:
                for k, v in vals.items():
                    setattr(existing, k, v)
            else:
                session.add(County(**vals))
        counts["counties"] = len(rows)

        # --- grants (upsert name) ---
        rows = load_rows(seed_dir / "grants.json")
        for i, raw in enumerate(rows):
            if not raw.get("name"):
                raise ValueError(f"grants.json[{i}]: missing name")
            _check_url(raw.get("url"), f"grants.json[{i}]")
            existing = session.query(Grant).filter_by(name=raw["name"]).first()
            vals = {
                "name": raw["name"],
                "agency": raw.get("agency"),
                "jurisdiction": raw.get("jurisdiction"),
                "category": raw.get("category"),
                "who": raw.get("who"),
                "detail": raw.get("detail"),
                "url": raw.get("url") or raw.get("source_url"),
            }
            if existing:
                for k, v in vals.items():
                    setattr(existing, k, v)
            else:
                session.add(Grant(**vals))
        counts["grants"] = len(rows)

        # --- businesses (upsert name) ---
        rows = load_rows(seed_dir / "businesses.json")
        business_as_of = load_provenance(seed_dir / "businesses.json").get("as_of")
        for i, raw in enumerate(rows):
            if not raw.get("name"):
                raise ValueError(f"businesses.json[{i}]: missing name")
            existing = session.query(Business).filter_by(name=raw["name"]).first()
            # Seed field aliases: outlook->orientation, location->town,
            # avg_score->avg, dimensions->dims (plus lighthouse_score kept).
            dims = raw.get("dims") if "dims" in raw else raw.get("dimensions")
            if isinstance(dims, dict) and raw.get("lighthouse_score") is not None:
                dims = {**dims, "lighthouse_score": raw["lighthouse_score"]}
            town = raw.get("town")
            state = raw.get("state")
            if isinstance(raw.get("location"), str):
                location_parts = [part.strip() for part in raw["location"].split(",")]
                if not town and location_parts:
                    town = location_parts[0]
                if not state and len(location_parts) > 1:
                    state_parts = location_parts[1].split()
                    state = state_parts[0].upper() if state_parts else None
            if state is not None and (
                not isinstance(state, str) or len(state) != 2 or not state.isalpha()
            ):
                raise ValueError(f"businesses.json[{i}]: state must be a two-letter postal code")
            vals = {
                "name": raw["name"],
                "kind": raw.get("kind"),
                "orientation": raw.get("orientation") or raw.get("outlook"),
                "town": town,
                "state": state.upper() if state else None,
                "offers": raw.get("offers"),
                "dims_json": _as_json(dims),
                "lighthouse": bool(raw.get("lighthouse", False)),
                "avg": raw.get("avg") if raw.get("avg") is not None else raw.get("avg_score"),
                "verdict": raw.get("verdict"),
                "assessment_as_of": raw.get("assessment_as_of") or business_as_of,
                "verification_status": raw.get("verification_status")
                or "historical_snapshot_unverified",
            }
            if existing:
                for k, v in vals.items():
                    setattr(existing, k, v)
            else:
                session.add(Business(**vals))
        counts["businesses"] = len(rows)

        # --- cases (upsert title) ---
        rows = load_rows(seed_dir / "cases.json")
        for i, raw in enumerate(rows):
            if not raw.get("title"):
                raise ValueError(f"cases.json[{i}]: missing title")
            existing = session.query(Case).filter_by(title=raw["title"]).first()
            vals = {
                "title": raw["title"],
                "period": raw.get("period"),
                "gi_score": raw.get("gi_score"),
                "risk": raw.get("risk"),
                "anchor": raw.get("anchor") or raw.get("primary_answer"),
                "diagnosis": raw.get("diagnosis"),
            }
            if existing:
                for k, v in vals.items():
                    setattr(existing, k, v)
            else:
                session.add(Case(**vals))
        counts["cases"] = len(rows)

        # --- proposals (upsert town+concept) ---
        rows = load_rows(seed_dir / "proposals.json")
        for i, raw in enumerate(rows):
            existing = (
                session.query(Proposal)
                .filter_by(town=raw.get("town"), concept=raw.get("concept"))
                .first()
            )
            vals = {
                "town": raw.get("town"),
                "county": raw.get("county"),
                "concept": raw.get("concept"),
                "model": raw.get("model"),
                "why": raw.get("why") or raw.get("why_here"),
            }
            if existing:
                for k, v in vals.items():
                    setattr(existing, k, v)
            else:
                session.add(Proposal(**vals))
        counts["proposals"] = len(rows)

        session.commit()
        if engine.dialect.name == "postgresql":
            session.execute(
                text(
                    "INSERT INTO beacon_geographies (beacon_id, location) "
                    "SELECT id, ST_SetSRID(ST_MakePoint(lng, lat), 4326)::geography "
                    "FROM beacons WHERE lat IS NOT NULL AND lng IS NOT NULL "
                    "ON CONFLICT (beacon_id) DO UPDATE "
                    "SET location = EXCLUDED.location, updated_at = now()"
                )
            )
            session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()

    print("Seed complete: " + ", ".join(f"{k}={v}" for k, v in counts.items()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
