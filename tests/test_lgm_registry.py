"""Tests for the legacy Love, Grace, Mercy registry and its evidence boundaries."""

from scripts.build_lgm_registry import (
    build_registry,
    build_registry_from_files,
    validate_registry,
)


def test_legacy_beacon_and_directory_duplicates_merge_without_losing_sources():
    beacons = [
        {
            "name": "River Bend Food Pantry",
            "category": "Food & Provision",
            "address": "716 Locust St",
            "town": "Mount Vernon",
            "state": "IN",
            "county": "Posey",
            "lat": 37.936107,
            "lng": -87.893082,
            "description": "Food pantry serving local families.",
            "website": "https://riverbend.example.org/",
        }
    ]
    directories = [
        {
            "name": "River Bend Food Pantry",
            "category": "Nonprofits & Help",
            "subcategory": "Food pantry",
            "address": "716 Locust St",
            "town": "Mount Vernon",
            "state": "IN",
            "county": "Posey",
            "source_name": "Community directory",
            "source_url": "https://directory.example.org/river-bend",
            "status": "verified",
            "verified_on": "2026-11-28",
        }
    ]

    registry = build_registry(beacons, directories, "2026-11")
    assert registry["source_record_count"] == 2
    assert registry["entity_count"] == 1
    entity = registry["records"][0]
    assert set(entity["record_types"]) == {"legacy_beacon", "legacy_directory"}
    assert entity["pillar_candidates"] == ["Love"]
    assert entity["legacy_snapshot_reported_verified"] is True
    assert entity["enterprise_verification_status"] == "pending_reverification"
    assert entity["latitude"] == 37.936107
    assert len(entity["source_records"]) == 2
    assert entity["lighthouse_score"] is None
    assert entity["dimension_scores"] is None
    assert entity["net_verdict"] is None
    assert validate_registry(registry) == []


def test_pillar_candidate_rules_preserve_all_three_lgm_pillars():
    beacons = [
        {"name": "Food Pantry", "category": "Food & Provision", "state": "IN"},
        {"name": "Open Door Church", "category": "Faith Anchor", "state": "IN"},
        {"name": "Family Shelter", "category": "Housing & Aid", "state": "IN"},
    ]
    registry = build_registry(beacons, [], "2026-11")
    by_name = {item["name"]: item for item in registry["records"]}

    assert by_name["Food Pantry"]["pillar_candidates"] == ["Love"]
    assert by_name["Open Door Church"]["pillar_candidates"] == ["Grace"]
    assert by_name["Family Shelter"]["pillar_candidates"] == ["Mercy"]
    assert all(
        item["pillar_classification_status"] == "candidate_pending_editorial_confirmation"
        for item in registry["records"]
    )


def test_seed_snapshot_contains_61_beacons_and_216_directory_records():
    registry = build_registry_from_files()
    assert registry["legacy_beacon_count"] == 61
    assert registry["legacy_directory_count"] == 216
    assert registry["source_record_count"] == 277
    assert registry["geocoded_entity_count"] == 61
    assert registry["enterprise_verified_count"] == 0
    assert validate_registry(registry) == []


def test_validator_rejects_duplicate_entity_ids_and_fabricated_scores():
    registry = build_registry(
        [{"name": "Food Pantry", "category": "Food & Provision", "state": "IN"}],
        [],
        "2026-11",
    )
    duplicate = dict(registry["records"][0])
    registry["records"].append(duplicate)
    registry["records"][0]["lighthouse_score"] = 88

    errors = validate_registry(registry)
    assert any("duplicate entity_id" in error for error in errors)
    assert any("legacy registry must not contain Lighthouse scores" in error for error in errors)
