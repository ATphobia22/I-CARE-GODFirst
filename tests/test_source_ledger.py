from copy import deepcopy

from scripts.validate_source_ledger import load_ledger, validate_ledger


def test_committed_source_ledger_passes_all_integrity_rules() -> None:
    errors = validate_ledger(load_ledger())
    assert errors == [], "\\n".join(errors)


def test_duplicate_source_ids_are_rejected() -> None:
    ledger = deepcopy(load_ledger())
    ledger["source_records"].append(deepcopy(ledger["source_records"][0]))
    errors = validate_ledger(ledger)
    assert any("duplicate source_id" in error for error in errors)


def test_duplicate_canonical_urls_are_rejected_after_normalization() -> None:
    ledger = deepcopy(load_ledger())
    duplicate = deepcopy(ledger["source_records"][0])
    duplicate["source_id"] = "test.duplicate.url"
    duplicate["canonical_url"] = ledger["source_records"][0]["canonical_url"].rstrip("/") + "/"
    ledger["source_records"].append(duplicate)
    errors = validate_ledger(ledger)
    assert any("duplicate canonical_url" in error for error in errors)


def test_each_state_must_have_registered_grant_sources() -> None:
    ledger = deepcopy(load_ledger())
    ledger["state_coverage"][0]["grant_source_ids"] = []
    errors = validate_ledger(ledger)
    assert any("has no grant_source_ids" in error for error in errors)


def test_all_source_relationships_must_resolve() -> None:
    ledger = deepcopy(load_ledger())
    ledger["source_records"][0]["related_source_ids"] = ["missing.source.id"]
    errors = validate_ledger(ledger)
    assert any("unknown related_source_id" in error for error in errors)


def test_pending_candidates_must_not_have_editorial_scores() -> None:
    ledger = deepcopy(load_ledger())
    candidate = next(
        item
        for item in ledger["entity_discoveries"]
        if item.get("candidate_status") == "pending_editorial_assessment"
    )
    candidate["lighthouse_score"] = 88
    errors = validate_ledger(ledger)
    assert any("pending candidate contains a Lighthouse score" in error for error in errors)


def test_opportunity_source_references_must_resolve() -> None:
    ledger = deepcopy(load_ledger())
    ledger["funding_opportunities"][0]["source_id"] = "missing.source.id"
    errors = validate_ledger(ledger)
    assert any("unknown opportunity source_id" in error for error in errors)
