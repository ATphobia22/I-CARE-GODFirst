"""Reference-data endpoints: towns, counties, grants, businesses, cases,
proposals, thinnest-coverage towns, and provenance (/api/sources)."""

from __future__ import annotations

import json
from pathlib import Path
from urllib.parse import urlparse

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import Beacon, Business, Case, County, Directory, Grant, Proposal, Town
from ..schemas import (
    BusinessOut,
    CaseOut,
    CountyOut,
    GrantOut,
    LighthouseAssessmentOut,
    ProposalOut,
    SourceOut,
    ThinnestOut,
    TownOut,
)

router = APIRouter(prefix="/api", tags=["reference"])

MAX_LIMIT = 100

# data/seed/thinnest.json is served read-only straight from the file at
# runtime (no table, no migration): it is a 4-row derived ranking, not a
# dataset the API writes to. /api/proposals covers the franchise proposals
# for these towns; this endpoint covers the ranking itself.
SEED_DIR = Path(__file__).resolve().parents[3] / "data" / "seed"


def _load_thinnest() -> tuple[list[dict], dict]:
    doc = json.loads((SEED_DIR / "thinnest.json").read_text(encoding="utf-8"))
    rows = doc.get("rows", []) if isinstance(doc, dict) else doc
    prov = doc.get("provenance", {}) if isinstance(doc, dict) else {}
    return rows, prov


def _page(query, limit: int, offset: int, serialize):
    total = query.count()
    rows = query.limit(limit).offset(offset).all()
    return {"items": [serialize(r) for r in rows], "total": total, "limit": limit, "offset": offset}


def _json_field(raw: str | None):
    if not raw:
        return None
    try:
        return json.loads(raw)
    except (ValueError, TypeError):
        return raw


def _county_out(r: County) -> CountyOut:
    out = CountyOut.model_validate(r)
    out.doing_json = _json_field(r.doing_json)
    out.needs_json = _json_field(r.needs_json)
    return out


def _business_out(r: Business) -> BusinessOut:
    out = BusinessOut.model_validate(r)
    out.dims_json = _json_field(r.dims_json)
    return out


@router.get("/towns")
def list_towns(
    limit: int = Query(default=50, ge=1, le=MAX_LIMIT),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    return _page(db.query(Town).order_by(Town.name), limit, offset, TownOut.model_validate)


@router.get("/counties")
def list_counties(
    limit: int = Query(default=50, ge=1, le=MAX_LIMIT),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    return _page(db.query(County).order_by(County.county), limit, offset, _county_out)


@router.get("/grants")
def list_grants(
    limit: int = Query(default=50, ge=1, le=MAX_LIMIT),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    return _page(db.query(Grant).order_by(Grant.name), limit, offset, GrantOut.model_validate)


@router.get("/businesses")
def list_businesses(
    limit: int = Query(default=50, ge=1, le=MAX_LIMIT),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    return _page(db.query(Business).order_by(Business.name), limit, offset, _business_out)



@router.get("/lighthouse/assessments")
def list_lighthouse_assessments(
    q: str | None = Query(default=None, min_length=1, max_length=120),
    state: str | None = Query(default=None, min_length=2, max_length=2, pattern=r"^[A-Za-z]{2}$"),
    verdict: str | None = Query(default=None, min_length=1, max_length=32),
    limit: int = Query(default=50, ge=1, le=MAX_LIMIT),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    """Return historical Lighthouse Test scorecards with their editorial scope explicit.

    Scores are preserved as supplied by the family snapshot. This endpoint does
    not independently verify current business operation or owner conduct.
    """
    query = db.query(Business)
    if q:
        like = f"%{q}%"
        query = query.filter(
            Business.name.ilike(like)
            | Business.town.ilike(like)
            | Business.offers.ilike(like)
        )
    if state:
        query = query.filter(Business.state == state.upper())
    if verdict:
        query = query.filter(Business.verdict.ilike(verdict))
    total = query.count()
    rows = (
        query.order_by(Business.state, Business.town, Business.name)
        .limit(limit)
        .offset(offset)
        .all()
    )
    dimension_names = (
        "financial",
        "psychological",
        "physical",
        "vocational",
        "spiritual",
    )
    items: list[LighthouseAssessmentOut] = []
    for row in rows:
        raw_dimensions = _json_field(row.dims_json)
        raw_dimensions = raw_dimensions if isinstance(raw_dimensions, dict) else {}
        dimensions: dict[str, float | None] = {}
        for name in dimension_names:
            value = raw_dimensions.get(name)
            dimensions[name] = (
                float(value)
                if isinstance(value, (int, float))
                and not isinstance(value, bool)
                and 0 <= value <= 100
                else None
            )
        raw_lighthouse_score = raw_dimensions.get("lighthouse_score")
        lighthouse_score = (
            float(raw_lighthouse_score)
            if isinstance(raw_lighthouse_score, (int, float))
            and not isinstance(raw_lighthouse_score, bool)
            and 0 <= raw_lighthouse_score <= 100
            else None
        )
        complete = (
            all(value is not None for value in dimensions.values())
            and lighthouse_score is not None
        )
        items.append(
            LighthouseAssessmentOut(
                id=row.id,
                name=row.name,
                kind=row.kind,
                town=row.town,
                state=row.state,
                public_offer=row.offers,
                dimensions=dimensions,
                lighthouse_score=lighthouse_score,
                net_score=row.avg,
                net_verdict=row.verdict,
                assessment_as_of=row.assessment_as_of,
                assessment_status=(
                    "historical_snapshot_unverified" if complete else "incomplete_legacy_record"
                ),
                verification_status=row.verification_status,
            )
        )
    return {
        "items": [item.model_dump() for item in items],
        "total": total,
        "limit": limit,
        "offset": offset,
    }


@router.get("/cases")
def list_cases(
    limit: int = Query(default=50, ge=1, le=MAX_LIMIT),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    return _page(db.query(Case).order_by(Case.title), limit, offset, CaseOut.model_validate)


@router.get("/proposals")
def list_proposals(
    limit: int = Query(default=50, ge=1, le=MAX_LIMIT),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    return _page(
        db.query(Proposal).order_by(Proposal.id), limit, offset, ProposalOut.model_validate
    )


@router.get("/coverage/thinnest")
def list_thinnest(
    limit: int = Query(default=50, ge=1, le=MAX_LIMIT),
    offset: int = Query(default=0, ge=0),
):
    """The four thinnest-coverage towns, ranked by nearest-beacon distance.

    Read from data/seed/thinnest.json at request time (no DB table).
    Provenance: iCARE family version index.html, November 2026 snapshot.
    """
    rows, prov = _load_thinnest()
    items = [ThinnestOut.model_validate(r) for r in rows]
    total = len(items)
    page = items[offset : offset + limit]
    return {
        "items": [i.model_dump() for i in page],
        "total": total,
        "limit": limit,
        "offset": offset,
        "provenance": prov,
    }


@router.get("/sources")
def list_sources(db: Session = Depends(get_db)):
    """Provenance per dataset: source, as_of, counts, source domains.
    as_of/source come from the seeded rows themselves (beacons.as_of,
    directories.source_name/source_url/verified_on); where a dataset carries
    no per-row provenance, source is reported as 'seed data (see data/seed)'.
    """
    out: list[SourceOut] = []

    def domain(url: str | None) -> str | None:
        if not url:
            return None
        try:
            return urlparse(url).netloc or None
        except ValueError:
            return None

    beacon_rows = db.query(Beacon).all()
    as_of = next((b.as_of for b in beacon_rows if b.as_of), None)
    out.append(
        SourceOut(
            dataset="beacons",
            source="iCARE beacon list (seed data)",
            source_url=None,
            source_domain=None,
            as_of=as_of,
            count=len(beacon_rows),
        )
    )

    dir_rows = db.query(Directory).all()
    dir_sources = sorted(
        {(d.source_name, d.source_url) for d in dir_rows if d.source_name or d.source_url}
    )
    dir_as_of = next((d.verified_on for d in dir_rows if d.verified_on), None)
    out.append(
        SourceOut(
            dataset="directories",
            source="; ".join(s[0] or s[1] or "" for s in dir_sources[:5])
            or "directory research (seed data)",
            source_url=dir_sources[0][1] if dir_sources else None,
            source_domain=domain(dir_sources[0][1]) if dir_sources else None,
            as_of=dir_as_of,
            count=len(dir_rows),
        )
    )
    for name, model in [
        ("towns", Town),
        ("counties", County),
        ("grants", Grant),
        ("businesses", Business),
        ("cases", Case),
        ("proposals", Proposal),
    ]:
        out.append(
            SourceOut(
                dataset=name,
                source="seed data (see data/seed)",
                source_url=None,
                source_domain=None,
                as_of=None,
                count=db.query(model).count(),
            )
        )
    # Thinnest-coverage ranking: no table, counted from the seed file.
    thin_rows, thin_prov = _load_thinnest()
    out.append(
        SourceOut(
            dataset="thinnest",
            source="seed data (see data/seed/thinnest.json)",
            source_url=None,
            source_domain=None,
            as_of=thin_prov.get("as_of"),
            count=len(thin_rows),
        )
    )
    return {"items": out, "total": len(out), "limit": len(out), "offset": 0}
