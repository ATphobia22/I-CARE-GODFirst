from __future__ import annotations

import argparse
import json
import math
import re
import sys
from datetime import datetime
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit, urlunsplit


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_LEDGER_PATH = ROOT / "data" / "registry" / "source-ledger.json"
EXPECTED_STATE_CODES = {
    "AL", "AK", "AZ", "AR", "CA", "CO", "CT", "DE", "FL", "GA",
    "HI", "ID", "IL", "IN", "IA", "KS", "KY", "LA", "ME", "MD",
    "MA", "MI", "MN", "MS", "MO", "MT", "NE", "NV", "NH", "NJ",
    "NM", "NY", "NC", "ND", "OH", "OK", "OR", "PA", "RI", "SC",
    "SD", "TN", "TX", "UT", "VT", "VA", "WA", "WV", "WI", "WY",
}
COMMIT_PATTERN = re.compile(r"^[0-9a-f]{40}$")


def load_ledger(path: Path = DEFAULT_LEDGER_PATH) -> dict[str, Any]:
    """Load the canonical version-controlled iCARE research ledger."""
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ValueError("The source ledger root must be a JSON object.")
    return payload


def _normalized_url(value: str) -> str | None:
    parsed = urlsplit(value.strip())
    if parsed.scheme.lower() not in {"http", "https"} or not parsed.netloc:
        return None
    path = parsed.path.rstrip("/") or "/"
    return urlunsplit(
        (
            parsed.scheme.lower(),
            parsed.netloc.lower(),
            path,
            parsed.query,
            parsed.fragment,
        )
    )


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def validate_ledger(ledger: dict[str, Any]) -> list[str]:
    """Return all source, geography, opportunity, and audit integrity errors."""
    errors: list[str] = []
    if ledger.get("registry_id") != "icare-godfirst-usa-source-ledger":
        errors.append("registry_id must be icare-godfirst-usa-source-ledger")

    source_records = ledger.get("source_records")
    state_coverage = ledger.get("state_coverage")
    discoveries = ledger.get("entity_discoveries")
    opportunities = ledger.get("funding_opportunities")
    audit_events = ledger.get("audit_events")
    collections = {
        "source_records": source_records,
        "state_coverage": state_coverage,
        "entity_discoveries": discoveries,
        "funding_opportunities": opportunities,
        "audit_events": audit_events,
    }
    for name, collection in collections.items():
        if not isinstance(collection, list):
            errors.append(f"{name} must be an array")
    if any(not isinstance(collection, list) for collection in collections.values()):
        return errors

    source_ids: set[str] = set()
    normalized_urls: dict[str, str] = {}
    for index, source in enumerate(source_records):
        if not isinstance(source, dict):
            errors.append(f"source_records[{index}] must be an object")
            continue
        source_id = source.get("source_id")
        if not isinstance(source_id, str) or not source_id.strip():
            errors.append(f"source_records[{index}] has an empty source_id")
        elif source_id in source_ids:
            errors.append(f"duplicate source_id: {source_id}")
        else:
            source_ids.add(source_id)

        canonical_url = source.get("canonical_url")
        if canonical_url is not None:
            if not isinstance(canonical_url, str):
                errors.append(f"source {source_id} canonical_url must be a string or null")
            else:
                normalized = _normalized_url(canonical_url)
                if normalized is None:
                    errors.append(f"source {source_id} has an invalid canonical_url")
                elif normalized in normalized_urls:
                    errors.append(
                        f"duplicate canonical_url: {canonical_url} "
                        f"also used by {normalized_urls[normalized]}"
                    )
                else:
                    normalized_urls[normalized] = str(source_id)

        for related_id in source.get("related_source_ids") or []:
            if related_id not in source_ids and related_id not in {
                item.get("source_id")
                for item in source_records
                if isinstance(item, dict)
            }:
                errors.append(
                    f"source {source_id} has unknown related_source_id {related_id}"
                )

        for url_field in ("endpoint_url",):
            endpoint = source.get(url_field)
            if endpoint is not None and (
                not isinstance(endpoint, str) or _normalized_url(endpoint) is None
            ):
                errors.append(f"source {source_id} has an invalid {url_field}")

    state_codes: set[str] = set()
    for index, state in enumerate(state_coverage):
        if not isinstance(state, dict):
            errors.append(f"state_coverage[{index}] must be an object")
            continue
        code = state.get("state_code")
        if not isinstance(code, str) or code not in EXPECTED_STATE_CODES:
            errors.append(f"state_coverage[{index}] has an invalid state_code")
        elif code in state_codes:
            errors.append(f"duplicate state_code: {code}")
        else:
            state_codes.add(code)

        grant_ids = state.get("grant_source_ids")
        if not isinstance(grant_ids, list) or not grant_ids:
            errors.append(f"state {code} has no grant_source_ids")
        else:
            if len(grant_ids) != len(set(grant_ids)):
                errors.append(f"state {code} has duplicate grant_source_ids")
            for source_id in grant_ids:
                if source_id not in source_ids:
                    errors.append(
                        f"state {code} references unknown grant source_id {source_id}"
                    )
        for source_id in state.get("regional_grant_source_ids") or []:
            if source_id not in source_ids:
                errors.append(
                    f"state {code} references unknown regional source_id {source_id}"
                )

    missing_states = EXPECTED_STATE_CODES - state_codes
    unexpected_states = state_codes - EXPECTED_STATE_CODES
    if len(state_coverage) != 50:
        errors.append(f"state_coverage must contain exactly 50 rows, got {len(state_coverage)}")
    if missing_states:
        errors.append(f"missing state rows: {', '.join(sorted(missing_states))}")
    if unexpected_states:
        errors.append(f"unexpected state rows: {', '.join(sorted(unexpected_states))}")

    candidate_ids: set[str] = set()
    for index, candidate in enumerate(discoveries):
        if not isinstance(candidate, dict):
            errors.append(f"entity_discoveries[{index}] must be an object")
            continue
        candidate_id = candidate.get("candidate_id")
        if not isinstance(candidate_id, str) or not candidate_id.strip():
            errors.append(f"entity_discoveries[{index}] has an empty candidate_id")
        elif candidate_id in candidate_ids:
            errors.append(f"duplicate candidate_id: {candidate_id}")
        else:
            candidate_ids.add(candidate_id)

        latitude = candidate.get("latitude")
        longitude = candidate.get("longitude")
        if not _is_number(latitude) or not _is_number(longitude):
            errors.append(f"candidate {candidate_id} must have numeric latitude and longitude")
        elif (
            not math.isfinite(float(latitude))
            or not math.isfinite(float(longitude))
            or not -90 <= float(latitude) <= 90
            or not -180 <= float(longitude) <= 180
        ):
            errors.append(f"candidate {candidate_id} has out-of-range coordinates")

        if not isinstance(candidate.get("mapbox_id"), str) or not candidate.get("mapbox_id"):
            errors.append(f"candidate {candidate_id} is missing mapbox_id")
        geocoding_source_id = candidate.get("geocoding_source_id")
        if geocoding_source_id not in source_ids:
            errors.append(
                f"candidate {candidate_id} references unknown geocoding_source_id "
                f"{geocoding_source_id}"
            )
        for source_id in candidate.get("source_ids") or []:
            if source_id not in source_ids:
                errors.append(
                    f"candidate {candidate_id} references unknown source_id {source_id}"
                )
        for evidence_url in candidate.get("evidence_urls") or []:
            if not isinstance(evidence_url, str) or _normalized_url(evidence_url) is None:
                errors.append(f"candidate {candidate_id} has an invalid evidence URL")

        if candidate.get("candidate_status") == "pending_editorial_assessment":
            if candidate.get("lighthouse_score") is not None:
                errors.append(
                    f"pending candidate contains a Lighthouse score: {candidate_id}"
                )
            if candidate.get("net_verdict") is not None:
                errors.append(
                    f"pending candidate contains a net verdict: {candidate_id}"
                )

    opportunity_ids: set[str] = set()
    for index, opportunity in enumerate(opportunities):
        if not isinstance(opportunity, dict):
            errors.append(f"funding_opportunities[{index}] must be an object")
            continue
        opportunity_id = opportunity.get("opportunity_id")
        if not isinstance(opportunity_id, str) or not opportunity_id.strip():
            errors.append(f"funding_opportunities[{index}] has an empty opportunity_id")
        elif opportunity_id in opportunity_ids:
            errors.append(f"duplicate opportunity_id: {opportunity_id}")
        else:
            opportunity_ids.add(opportunity_id)
        source_id = opportunity.get("source_id")
        if source_id not in source_ids:
            errors.append(
                f"opportunity {opportunity_id} references unknown opportunity source_id "
                f"{source_id}"
            )
        for url_field in (
            "official_opportunity_url",
            "alternate_listing_url",
            "nofa_url",
            "application_url",
        ):
            url_value = opportunity.get(url_field)
            if url_value is not None and (
                not isinstance(url_value, str) or _normalized_url(url_value) is None
            ):
                errors.append(
                    f"opportunity {opportunity_id} has an invalid {url_field}"
                )

    audit_ids: set[str] = set()
    for index, event in enumerate(audit_events):
        if not isinstance(event, dict):
            errors.append(f"audit_events[{index}] must be an object")
            continue
        event_id = event.get("event_id")
        if not isinstance(event_id, str) or not event_id.strip():
            errors.append(f"audit_events[{index}] has an empty event_id")
        elif event_id in audit_ids:
            errors.append(f"duplicate event_id: {event_id}")
        else:
            audit_ids.add(event_id)
        commit = event.get("commit")
        if not isinstance(commit, str) or not COMMIT_PATTERN.fullmatch(commit):
            errors.append(f"audit event {event_id} has an invalid commit SHA")
        timestamp = event.get("timestamp_utc")
        try:
            if not isinstance(timestamp, str):
                raise ValueError("timestamp is not a string")
            datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
        except ValueError:
            errors.append(f"audit event {event_id} has an invalid timestamp_utc")

    return errors


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Validate the iCARE source ledger, state coverage, candidate map, "
            "and audit trail."
        )
    )
    parser.add_argument(
        "--ledger",
        type=Path,
        default=DEFAULT_LEDGER_PATH,
        help="Path to source-ledger.json (defaults to the repository registry file).",
    )
    args = parser.parse_args()
    try:
        ledger = load_ledger(args.ledger)
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        print(f"Ledger load failed: {exc}", file=sys.stderr)
        return 2

    errors = validate_ledger(ledger)
    if errors:
        print(f"Ledger validation failed with {len(errors)} error(s):", file=sys.stderr)
        for error in errors:
            print(f"- {error}", file=sys.stderr)
        return 1

    print(
        "Ledger validation passed: "
        f"sources={len(ledger['source_records'])}, "
        f"states={len(ledger['state_coverage'])}, "
        f"business_locations={len(ledger['entity_discoveries'])}, "
        f"funding_opportunities={len(ledger['funding_opportunities'])}, "
        f"audit_events={len(ledger['audit_events'])}."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
