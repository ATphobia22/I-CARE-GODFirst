"""National i-CARE USA live public-data adapters.

Only official Census TIGERweb and Grants.gov endpoints are queried. These
routes do not fabricate coverage, facility verification, or grant eligibility.
"""
from __future__ import annotations

import json
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx
from fastapi import APIRouter, Header, HTTPException, Query

from ..config import settings
from ..services.state_packages import STATE_DATA_ROOT, load_state_package

router = APIRouter(prefix="/api/usa", tags=["i-CARE USA"])

CENSUS_LAYER = "https://tigerweb.geo.census.gov/arcgis/rest/services/TIGERweb/State_County/MapServer"  # noqa: E501
GRANTS_SEARCH = "https://api.grants.gov/v1/api/search2"
CACHE_TTL = 3600
_cache: dict[str, tuple[float, Any]] = {}
STATE_FIPS = (
    "01", "02", "04", "05", "06", "08", "09", "10", "12", "13",
    "15", "16", "17", "18", "19", "20", "21", "22", "23", "24", "25",
    "26", "27", "28", "29", "30", "31", "32", "33", "34", "35", "36",
    "37", "38", "39", "40", "41", "42", "44", "45", "46", "47", "48",
    "49", "50", "51", "53", "54", "55", "56",
)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _cached(key: str) -> Any | None:
    item = _cache.get(key)
    if item is None:
        return None
    expires, value = item
    if time.monotonic() >= expires:
        _cache.pop(key, None)
        return None
    return value


def _store(key: str, value: Any) -> Any:
    _cache[key] = (time.monotonic() + CACHE_TTL, value)
    return value


async def _census_query(layer: int, where: str, fields: str) -> dict[str, Any]:
    params = {
        "where": where,
        "outFields": fields,
        "returnGeometry": "false",
        "orderByFields": "NAME",
        "f": "json",
    }
    async with httpx.AsyncClient(timeout=30.0, follow_redirects=True) as client:
        response = await client.get(f"{CENSUS_LAYER}/{layer}/query", params=params)
        response.raise_for_status()
        payload = response.json()
    if payload.get("error") or "features" not in payload:
        raise HTTPException(status_code=502, detail="Census TIGERweb returned an invalid response")
    return payload


SOURCE_LEDGER_PATH = (
    Path(__file__).resolve().parents[3] / "data" / "registry" / "source-ledger.json"
)


@router.get("/research/ledger")
def research_ledger() -> dict[str, Any]:
    """Expose the version-controlled research ledger and audit trail.

    The ledger is public reference metadata. It contains source URLs,
    state progress, discovered candidate locations, opportunity snapshots,
    and audit events; it does not certify providers or funding eligibility.
    """
    try:
        payload = json.loads(SOURCE_LEDGER_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise HTTPException(
            status_code=503,
            detail="iCARE research ledger is temporarily unavailable",
        ) from exc
    if (
        not isinstance(payload, dict)
        or payload.get("registry_id") != "icare-godfirst-usa-source-ledger"
        or not isinstance(payload.get("source_records"), list)
        or not isinstance(payload.get("state_coverage"), list)
        or len(payload["state_coverage"]) != 50
    ):
        raise HTTPException(
            status_code=503,
            detail="iCARE research ledger failed structural validation",
        )
    return payload


@router.get("/sources")
def national_sources() -> dict[str, Any]:
    return {
        "as_of": _now(),
        "sources": [
            {"name": "U.S. Census Bureau TIGERweb", "purpose": "Official state and county boundaries and GEOIDs", "url": CENSUS_LAYER, "refresh": "on demand; cached 1 hour"},  # noqa: E501
            {"name": "Grants.gov", "purpose": "Public federal funding opportunity discovery and details", "url": "https://www.grants.gov", "refresh": "on demand; cached 15 minutes"},  # noqa: E501
            {"name": "FEMA OpenFEMA", "purpose": "Disaster declarations and public mitigation program datasets", "url": "https://www.fema.gov/about/openfema", "refresh": "reference only; live adapter not yet connected"},  # noqa: E501
            {"name": "USDA Rural Development", "purpose": "Community Facilities program rules and notices", "url": "https://www.rd.usda.gov/programs-services/community-facilities", "refresh": "official program reference"},  # noqa: E501
            {"name": "EPA WIFIA", "purpose": "Water infrastructure loan financing", "url": "https://www.epa.gov/wifia", "refresh": "official program reference"},  # noqa: E501
        ],
        "coverage_policy": "No jurisdiction is a confirmed service gap unless an evidence-backed coverage assessment is independently approved.",  # noqa: E501
    }


@router.get("/states")
async def national_states() -> dict[str, Any]:
    key = "states"
    cached = _cached(key)
    if cached is not None:
        return cached
    state_list = ",".join(f"'{code}'" for code in STATE_FIPS)
    payload = await _census_query(0, f"STATE IN ({state_list})", "GEOID,STATE,NAME")
    items = [
        {"geoid": f["attributes"].get("GEOID"), "state_fips": f["attributes"].get("STATE"), "name": f["attributes"].get("NAME")}  # noqa: E501
        for f in payload["features"]
        if f.get("attributes", {}).get("GEOID") and f["attributes"].get("NAME")
    ]
    if len(items) != 50:
        raise HTTPException(status_code=502, detail=f"Census TIGERweb returned {len(items)} state records; expected 50")  # noqa: E501
    return _store(key, {"items": items, "total": len(items), "source": CENSUS_LAYER + "/0", "as_of": _now(), "verified_by": "U.S. Census Bureau TIGERweb"})  # noqa: E501


@router.get("/counties")
async def national_counties(state_fips: str = Query(pattern=r"^\d{2}$")) -> dict[str, Any]:
    if state_fips not in STATE_FIPS:
        raise HTTPException(status_code=422, detail="state_fips must identify one of the 50 U.S. states")  # noqa: E501
    key = f"counties:{state_fips}"
    cached = _cached(key)
    if cached is not None:
        return cached
    payload = await _census_query(1, f"STATE = '{state_fips}'", "GEOID,STATE,COUNTY,NAME")
    items = [
        {"geoid": f["attributes"].get("GEOID"), "state_fips": f["attributes"].get("STATE"), "county_fips": f["attributes"].get("COUNTY"), "name": f["attributes"].get("NAME")}  # noqa: E501
        for f in payload["features"]
        if f.get("attributes", {}).get("GEOID")
    ]
    return _store(key, {"items": items, "total": len(items), "state_fips": state_fips, "source": CENSUS_LAYER + "/1", "as_of": _now(), "verified_by": "U.S. Census Bureau TIGERweb"})  # noqa: E501


@router.get("/funding/search")
async def funding_search(
    keyword: str = Query(min_length=2, max_length=120),
    rows: int = Query(default=25, ge=1, le=100),
    status: str = Query(default="posted|forecasted", pattern=r"^(posted|forecasted|closed|archived)(\|(posted|forecasted|closed|archived))*$"),  # noqa: E501
) -> dict[str, Any]:
    key = f"grants:{keyword.casefold()}:{rows}:{status}"
    cached = _cached(key)
    if cached is not None:
        return cached
    body = {
        "rows": rows,
        "startRecordNum": 0,
        "keyword": keyword,
        "oppStatuses": status,
        "eligibilities": "",
        "agencies": "",
        "fundingCategories": "",
        "fundingInstruments": "",
        "aln": "",
    }
    try:
        async with httpx.AsyncClient(timeout=30.0, follow_redirects=True) as client:
            response = await client.post(GRANTS_SEARCH, json=body, headers={"Accept": "application/json"})  # noqa: E501
            response.raise_for_status()
            payload = response.json()
    except (httpx.HTTPError, ValueError) as exc:
        raise HTTPException(status_code=502, detail="Grants.gov opportunity search is temporarily unavailable") from exc  # noqa: E501
    if payload.get("errorcode") not in (0, "0") or not isinstance(payload.get("data"), dict):
        raise HTTPException(status_code=502, detail="Grants.gov returned an invalid opportunity response")  # noqa: E501
    data = payload["data"]
    result = {
        "items": data.get("oppHits") or [],
        "total": int(data.get("hitCount") or 0),
        "keyword": keyword,
        "status_filter": status,
        "source": GRANTS_SEARCH,
        "as_of": _now(),
        "eligibility_notice": "Search results are leads, not eligibility determinations. Confirm applicant type, geography, match, allowable costs, amendments, and deadline in the official opportunity package.",  # noqa: E501
    }
    _cache[key] = (time.monotonic() + 900, result)
    return result


@router.post("/cache/refresh")
def refresh_national_cache(x_admin_token: str | None = Header(default=None)) -> dict[str, Any]:
    """Invalidate public-data cache; requires the configured admin token."""
    if not settings.admin_token:
        raise HTTPException(status_code=503, detail="admin refresh disabled: ADMIN_TOKEN is not configured")  # noqa: E501
    if x_admin_token != settings.admin_token:
        raise HTTPException(status_code=401, detail="invalid admin token")
    count = len(_cache)
    _cache.clear()
    return {"status": "refreshed", "invalidated_entries": count, "as_of": _now()}



@router.get("/state/{state_code}/package")
def state_package(state_code: str) -> dict[str, Any]:
    """Return a validated, vintage-labelled state reference package."""
    try:
        package = load_state_package(STATE_DATA_ROOT, state_code.upper())
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except FileNotFoundError as exc:
        raise HTTPException(
            status_code=404,
            detail="state reference package is not published",
        ) from exc
    return {
        **package,
        "as_of": package["state"]["as_of"],
        "data_status": "official_reference_snapshot",
        "coverage_notice": (
            "County boundaries do not establish facility presence, service availability, "
            "or a service gap."
        ),
    }
