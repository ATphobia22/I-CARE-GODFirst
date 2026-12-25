"""Load and validate immutable state-specific reference packages."""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

STATE_DATA_ROOT = Path(__file__).resolve().parents[3] / "data" / "states"
_STATE_CODE = re.compile(r"^[A-Z]{2}$")
_FIPS = re.compile(r"^\d{2}$")
_COUNTY_FIPS = re.compile(r"^\d{3}$")
_GEOID = re.compile(r"^\d{5}$")


def _read_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"invalid JSON state package file: {path.name}") from exc


def _is_http_url(value: object) -> bool:
    if not isinstance(value, str):
        return False
    parsed = urlparse(value)
    return parsed.scheme in {"http", "https"} and bool(parsed.netloc)


def load_state_package(root: Path, state_code: str) -> dict[str, Any]:
    """Load one package, rejecting unsafe paths and inconsistent GEOIDs."""
    if not isinstance(state_code, str) or not _STATE_CODE.fullmatch(state_code):
        raise ValueError("state_code must be a two-letter uppercase postal abbreviation")

    state_dir = root / state_code
    state = _read_json(state_dir / "state.json")
    counties = _read_json(state_dir / "counties.json")
    sources = _read_json(state_dir / "sources.json")

    if not isinstance(state, dict) or state.get("state_code") != state_code:
        raise ValueError("state metadata code does not match package directory")
    state_fips = state.get("state_fips")
    if not isinstance(state_fips, str) or not _FIPS.fullmatch(state_fips):
        raise ValueError("state_fips must be a two-digit FIPS code")
    if not isinstance(state.get("name"), str) or not state["name"].strip():
        raise ValueError("state name is required")
    if not isinstance(state.get("county_count"), int) or state["county_count"] < 1:
        raise ValueError("county_count must be a positive integer")
    if not _is_http_url(state.get("source_url")):
        raise ValueError("state source_url must be an HTTP(S) URL")

    if not isinstance(counties, list) or len(counties) != state["county_count"]:
        raise ValueError("county records do not match county_count")
    seen_geoids: set[str] = set()
    for county in counties:
        if not isinstance(county, dict):
            raise ValueError("each county record must be an object")
        geoid = county.get("geoid")
        county_fips = county.get("county_fips")
        if not isinstance(geoid, str) or not _GEOID.fullmatch(geoid):
            raise ValueError("county GEOID must be five digits")
        if not isinstance(county_fips, str) or not _COUNTY_FIPS.fullmatch(county_fips):
            raise ValueError("county_fips must be three digits")
        if geoid != state_fips + county_fips:
            raise ValueError(f"county GEOID {geoid} does not match state FIPS and county FIPS")
        if geoid in seen_geoids:
            raise ValueError(f"county GEOIDs must be unique: {geoid}")
        seen_geoids.add(geoid)
        if not isinstance(county.get("name"), str) or not county["name"].strip():
            raise ValueError("county name is required")

    if not isinstance(sources, list) or not sources:
        raise ValueError("at least one official source is required")
    for source in sources:
        if not isinstance(source, dict) or not isinstance(source.get("name"), str):
            raise ValueError("each source requires a name")
        if not _is_http_url(source.get("url")):
            raise ValueError("each source URL must be an HTTP(S) URL")
        if not isinstance(source.get("purpose"), str) or not source["purpose"].strip():
            raise ValueError("each source requires a purpose")

    return {"state": state, "counties": counties, "sources": sources}
