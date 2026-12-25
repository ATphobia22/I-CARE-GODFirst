"""Build and validate the legacy Love, Grace, Mercy evidence registry."""

from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SEED_DIR = ROOT / "data" / "seed"
DEFAULT_OUTPUT = ROOT / "data" / "registry" / "love-grace-mercy.json"
PILLARS = ("Love", "Grace", "Mercy")
BEACON_CATEGORY_PILLARS = {
    "Food & Provision": ["Love"],
    "Housing & Aid": ["Mercy"],
    "Family Support": ["Mercy"],
    "Care & Counseling": ["Mercy"],
    "Faith Anchor": ["Grace"],
    "Learning": ["Grace"],
    "Youth & Purpose": ["Grace"],
    "Seniors & Veterans": ["Mercy"],
    "Community Center": ["Grace"],
}
LOVE_TERMS = re.compile(
    r"food|pantry|grocery|food bank|food distribution|meal|feeding|farm market",
    re.IGNORECASE,
)
MERCY_TERMS = re.compile(
    r"shelter|housing|clinic|health|hospital|behavioral|counsel|domestic violence|"
    r"crisis|family support|public health|senior|aging|veteran|emergency|aid",
    re.IGNORECASE,
)
GRACE_TERMS = re.compile(
    r"church|faith|youth|mentor|workforce|job training|library|community center|"
    r"learning|education|4-h|school",
    re.IGNORECASE,
)


def _load_rows(path: Path) -> list[dict[str, Any]]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(payload, dict):
        payload = payload.get("rows") or payload.get("items") or []
    if not isinstance(payload, list):
        raise ValueError(f"{path} must contain a JSON list or a rows/items object")
    if any(not isinstance(row, dict) for row in payload):
        raise ValueError(f"{path} contains a non-object row")
    return payload


def _normalized(value: object) -> str:
    raw = unicodedata.normalize("NFKD", str(value or "")).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", " ", raw.casefold()).strip()


def _identity_key(row: dict[str, Any]) -> str:
    parts = (
        _normalized(row.get("name")),
        _normalized(row.get("state")),
        _normalized(row.get("town")),
        _normalized(row.get("address")),
    )
    return "|".join(parts)


def _stable_slug(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", _normalized(value)).strip("-") or "unknown"


def _entity_id(identity_key: str) -> str:
    return f"entity-{_stable_slug(identity_key)}"


def _directory_pillars(row: dict[str, Any]) -> list[str]:
    text = " ".join(
        str(row.get(field) or "")
        for field in ("name", "category", "subcategory", "notes")
    )
    candidates: list[str] = []
    if LOVE_TERMS.search(text):
        candidates.append("Love")
    if MERCY_TERMS.search(text):
        candidates.append("Mercy")
    if GRACE_TERMS.search(text):
        candidates.append("Grace")
    return [pillar for pillar in PILLARS if pillar in candidates]


def _source_record(
    row: dict[str, Any],
    record_type: str,
    source_index: int,
) -> dict[str, Any]:
    if record_type == "legacy_beacon":
        source_url = row.get("website")
        legacy_status = "reported_verified_in_legacy_snapshot"
        legacy_verified = True
        verified_on = None
        source_name = "iCARE November 2026 legacy beacon snapshot"
    else:
        source_url = row.get("source_url") or row.get("website")
        legacy_status = row.get("status") or "unverified"
        verified_on = row.get("verified_on")
        legacy_verified = (
            str(row.get("status") or "").casefold() == "verified"
            and bool(verified_on)
        )
        source_name = row.get("source_name") or row.get("name")
    source_identity = "|".join(
        (
            record_type,
            str(row.get("name") or ""),
            str(source_url or ""),
            str(source_index),
        )
    )
    return {
        "source_record_id": f"source-{_stable_slug(source_identity)}",
        "record_type": record_type,
        "source_name": source_name,
        "source_url": source_url,
        "website": row.get("website"),
        "legacy_status": legacy_status,
        "legacy_verified": legacy_verified,
        "verified_on": verified_on,
        "category": row.get("category"),
        "subcategory": row.get("subcategory"),
    }


def build_registry(
    beacons: list[dict[str, Any]],
    directories: list[dict[str, Any]],
    as_of: str,
) -> dict[str, Any]:
    """Merge legacy beacons and directory entries without claiming current verification."""
    entities: dict[str, dict[str, Any]] = {}
    source_index = 0
    for record_type, rows in (
        ("legacy_beacon", beacons),
        ("legacy_directory", directories),
    ):
        for row in rows:
            if not isinstance(row.get("name"), str) or not row["name"].strip():
                raise ValueError(f"{record_type} row is missing a name")
            identity_key = _identity_key(row)
            entity_id = _entity_id(identity_key)
            if record_type == "legacy_beacon":
                pillar_candidates = BEACON_CATEGORY_PILLARS.get(
                    str(row.get("category") or ""),
                    [],
                )
            else:
                pillar_candidates = _directory_pillars(row)
            source = _source_record(row, record_type, source_index)
            source_index += 1
            entity = entities.get(entity_id)
            if entity is None:
                entity = {
                    "entity_id": entity_id,
                    "name": row["name"].strip(),
                    "category": row.get("category"),
                    "categories": [],
                    "address": row.get("address"),
                    "town": row.get("town"),
                    "state": str(row.get("state") or "").upper() or None,
                    "zip": row.get("zip"),
                    "county": row.get("county"),
                    "latitude": row.get("lat"),
                    "longitude": row.get("lng"),
                    "phone": row.get("phone"),
                    "website": row.get("website"),
                    "description": row.get("description") or row.get("notes"),
                    "record_types": [],
                    "source_records": [],
                    "pillar_candidates": [],
                    "pillar_classification_status": (
                        "candidate_pending_editorial_confirmation"
                        if pillar_candidates
                        else "needs_editorial_classification"
                    ),
                    "legacy_snapshot_reported_verified": False,
                    "legacy_directory_verified": False,
                    "enterprise_verification_status": "pending_reverification",
                    "assessment_status": "not_assessed",
                    "dimension_scores": None,
                    "lighthouse_score": None,
                    "net_verdict": None,
                }
                entities[entity_id] = entity
            if record_type not in entity["record_types"]:
                entity["record_types"].append(record_type)
            if row.get("category") and row["category"] not in entity["categories"]:
                entity["categories"].append(row["category"])
            if row.get("subcategory") and row["subcategory"] not in entity["categories"]:
                entity["categories"].append(row["subcategory"])
            if record_type == "legacy_beacon":
                entity["legacy_snapshot_reported_verified"] = True
                if row.get("lat") is not None and row.get("lng") is not None:
                    entity["latitude"] = row["lat"]
                    entity["longitude"] = row["lng"]
            elif source["legacy_verified"]:
                entity["legacy_directory_verified"] = True
            for pillar in pillar_candidates:
                if pillar not in entity["pillar_candidates"]:
                    entity["pillar_candidates"].append(pillar)
            entity["source_records"].append(source)

    records = sorted(
        entities.values(),
        key=lambda item: (
            str(item["state"] or ""),
            str(item["town"] or ""),
            str(item["name"]).casefold(),
            str(item["entity_id"]),
        ),
    )
    for entity in records:
        entity["record_types"].sort()
        entity["categories"].sort()
        entity["pillar_candidates"] = [
            pillar for pillar in PILLARS if pillar in entity["pillar_candidates"]
        ]
        if entity["pillar_candidates"]:
            entity["pillar_classification_status"] = (
                "candidate_pending_editorial_confirmation"
            )
        entity["source_records"].sort(key=lambda item: item["source_record_id"])

    geocoded_count = sum(
        1
        for entity in records
        if entity["latitude"] is not None and entity["longitude"] is not None
    )
    pillar_counts = {
        pillar: sum(pillar in entity["pillar_candidates"] for entity in records)
        for pillar in PILLARS
    }
    return {
        "registry_id": "icare-love-grace-mercy-legacy-registry",
        "schema_version": 1,
        "as_of": as_of,
        "source_record_count": len(beacons) + len(directories),
        "legacy_beacon_count": len(beacons),
        "legacy_directory_count": len(directories),
        "entity_count": len(records),
        "geocoded_entity_count": geocoded_count,
        "enterprise_verified_count": 0,
        "pillar_candidate_counts": pillar_counts,
        "records": records,
        "verification_policy": {
            "legacy_beacon_claim": (
                "The original iCARE snapshot is described as containing 61 verified beacons. "
                "The seed export does not retain a per-beacon verification date or evidence "
                "URL, so this is preserved as a legacy snapshot claim only."
            ),
            "enterprise_status": (
                "All legacy records require current independent enterprise reverification. "
                "Legacy directory status is retained as source provenance and is not promoted "
                "to current enterprise verification."
            ),
            "pillar_status": (
                "Pillar assignments are discovery candidates based on legacy categories or "
                "directory text. Editorial confirmation is required before a record is "
                "published as a Love, Grace, or Mercy beacon."
            ),
            "scoring": (
                "No new Lighthouse Test or Crisis Watch numerical scores are created by this "
                "registry builder."
            ),
        },
    }


def build_registry_from_files(seed_dir: Path = DEFAULT_SEED_DIR) -> dict[str, Any]:
    beacon_path = seed_dir / "beacons.json"
    directory_path = seed_dir / "directories.json"
    beacon_payload = json.loads(beacon_path.read_text(encoding="utf-8"))
    provenance = beacon_payload.get("provenance", {}) if isinstance(beacon_payload, dict) else {}
    as_of = str(provenance.get("as_of") or "unknown")
    return build_registry(
        _load_rows(beacon_path),
        _load_rows(directory_path),
        as_of,
    )


def _canonical_registry_for_comparison(registry: dict[str, Any]) -> dict[str, Any]:
    canonical = json.loads(json.dumps(registry))
    records = canonical.get("records", [])
    if isinstance(records, list):
        for record in records:
            if isinstance(record, dict) and isinstance(record.get("source_records"), list):
                record["source_records"].sort(
                    key=lambda source: str(source.get("source_record_id") or "")
                )
        records.sort(key=lambda record: str(record.get("entity_id") or ""))
    return canonical


def validate_registry(registry: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if registry.get("registry_id") != "icare-love-grace-mercy-legacy-registry":
        errors.append("invalid registry_id")
    records = registry.get("records")
    if not isinstance(records, list):
        return errors + ["records must be an array"]
    entity_ids: set[str] = set()
    source_count = 0
    geocoded_count = 0
    for record in records:
        entity_id = record.get("entity_id")
        if not isinstance(entity_id, str) or not entity_id:
            errors.append("record has an empty entity_id")
        elif entity_id in entity_ids:
            errors.append(f"duplicate entity_id: {entity_id}")
        else:
            entity_ids.add(entity_id)
        source_records = record.get("source_records")
        if not isinstance(source_records, list) or not source_records:
            errors.append(f"record {entity_id} has no source_records")
            source_records = []
        source_count += len(source_records)
        latitude = record.get("latitude")
        longitude = record.get("longitude")
        if (latitude is None) != (longitude is None):
            errors.append(f"record {entity_id} has incomplete coordinates")
        elif latitude is not None and longitude is not None:
            if not (-90 <= float(latitude) <= 90 and -180 <= float(longitude) <= 180):
                errors.append(f"record {entity_id} has out-of-range coordinates")
            else:
                geocoded_count += 1
        if any(pillar not in PILLARS for pillar in record.get("pillar_candidates", [])):
            errors.append(f"record {entity_id} has an invalid pillar candidate")
        if record.get("enterprise_verification_status") != "pending_reverification":
            errors.append(f"legacy record {entity_id} has an invalid enterprise status")
        if record.get("lighthouse_score") is not None:
            errors.append(
                f"legacy registry must not contain Lighthouse scores: {entity_id}"
            )
        if record.get("dimension_scores") is not None or record.get("net_verdict") is not None:
            errors.append(f"legacy registry must not contain editorial scores: {entity_id}")
        for source in source_records:
            url = source.get("source_url")
            if url is not None and not str(url).startswith(("http://", "https://")):
                errors.append(f"record {entity_id} has an invalid source URL")
    if source_count != registry.get("source_record_count"):
        errors.append("source_record_count does not match source_records")
    if geocoded_count != registry.get("geocoded_entity_count"):
        errors.append("geocoded_entity_count does not match record coordinates")
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Build and validate the Love, Grace, Mercy legacy discovery registry."
    )
    parser.add_argument("--seed-dir", type=Path, default=DEFAULT_SEED_DIR)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    try:
        registry = build_registry_from_files(args.seed_dir)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"Love Grace Mercy registry build failed: {exc}", file=sys.stderr)
        return 2
    errors = validate_registry(registry)
    if errors:
        print("Love Grace Mercy registry validation failed:", file=sys.stderr)
        for error in errors:
            print(f"- {error}", file=sys.stderr)
        return 1
    rendered = json.dumps(registry, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
    if args.check:
        if not args.output.exists():
            print(f"registry file is missing: {args.output}", file=sys.stderr)
            return 1
        try:
            current_registry = json.loads(args.output.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            print(f"Love Grace Mercy registry JSON is invalid: {exc}", file=sys.stderr)
            return 1
        if _canonical_registry_for_comparison(
            current_registry
        ) != _canonical_registry_for_comparison(
            registry
        ):
            print(
                "Love Grace Mercy registry content is stale; rebuild it with "
                "scripts/build_lgm_registry.py.",
                file=sys.stderr,
            )
            return 1
        print(
            f"Love Grace Mercy registry passed: source_records={registry['source_record_count']}, "
            f"entities={registry['entity_count']}, geocoded={registry['geocoded_entity_count']}."
        )
        return 0
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(rendered, encoding="utf-8")
    print(
        f"Love Grace Mercy registry written: source_records={registry['source_record_count']}, "
        f"entities={registry['entity_count']}, geocoded={registry['geocoded_entity_count']}."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
