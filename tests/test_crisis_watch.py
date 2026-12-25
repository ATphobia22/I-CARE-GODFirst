"""Tests for deduplicated, unscored, region-tagged Crisis Watch ingestion."""

import json
from datetime import datetime, timezone
from pathlib import Path

import pytest

from scripts.ingest_crisis_watch import (
    canonicalize_url,
    ingest_articles,
    normalize_article,
)
from scripts.publish_crisis_watch import build_import_batch
from scripts.validate_crisis_watch import validate_crisis_watch


def test_canonicalize_url_removes_tracking_and_fragment():
    normalized = canonicalize_url(
        "HTTPS://News.Example.org/story?id=42&utm_source=mail#section"
    )
    assert normalized == "https://news.example.org/story?id=42"


def test_normalize_article_creates_unscored_review_candidate():
    item = normalize_article(
        {
            "url": "https://news.example.org/story?utm_source=gdelt",
            "title": "Community clinic opens after volunteer campaign",
            "seendate": "20261225T120000Z",
            "domain": "news.example.org",
            "sourcecountry": "US",
            "language": "English",
        },
        region="Midwest",
        theme="positive_opportunity",
        state_codes=["IL", "IN"],
        collected_at=datetime(2026, 12, 25, 12, 30, tzinfo=timezone.utc),
    )

    assert item["source_url"] == "https://news.example.org/story"
    assert item["publisher_domain"] == "news.example.org"
    assert item["region"] == "Midwest"
    assert item["search_theme"] == "positive_opportunity"
    assert item["query_state_codes"] == ["IL", "IN"]
    assert item["editorial_status"] == "pending_editorial_review"
    assert item["impact_dimensions"] is None
    assert item["planning_horizons"] is None
    assert item["positive_counterweights"] == []
    assert item["numeric_scores"] is None
    assert item["reviewer_id"] is None


def test_invalid_or_non_http_articles_are_rejected():
    with pytest.raises(ValueError):
        canonicalize_url("javascript:alert(1)")
    with pytest.raises(ValueError):
        normalize_article(
            {"url": "https://news.example.org/story"},
            region="Midwest",
            theme="hard_story",
            state_codes=["IL"],
            collected_at=datetime(2026, 12, 25, tzinfo=timezone.utc),
        )


def test_ingestion_deduplicates_urls_and_preserves_existing_editorial_state(tmp_path: Path):
    articles = [
        (
            {
                "url": "https://news.example.org/story?utm_source=one",
                "title": "Community clinic opens",
                "seendate": "20261225T120000Z",
                "domain": "news.example.org",
                "sourcecountry": "US",
                "language": "English",
            },
            "Midwest",
            "positive_opportunity",
            ["IL", "IN"],
        ),
        (
            {
                "url": "https://NEWS.EXAMPLE.ORG/story#top",
                "title": "Community clinic opens",
                "seendate": "20261225T120000Z",
                "domain": "news.example.org",
                "sourcecountry": "US",
                "language": "English",
            },
            "Midwest",
            "hard_story",
            ["IL", "IN"],
        ),
    ]
    now = datetime(2026, 12, 25, 12, 30, tzinfo=timezone.utc)
    first = ingest_articles(tmp_path, articles, now=now)
    assert first["new_story_count"] == 1
    assert first["duplicate_match_count"] == 1

    story_id = first["new_story_ids"][0]
    story_path = tmp_path / "stories" / f"{story_id}.json"
    saved = json.loads(story_path.read_text(encoding="utf-8"))
    saved["editorial_status"] = "reviewed"
    saved["reviewer_id"] = "editor-1"
    saved["positive_counterweights"] = [{"description": "Verified volunteer response"}]
    story_path.write_text(json.dumps(saved), encoding="utf-8")

    second = ingest_articles(tmp_path, articles, now=now)
    updated = json.loads(story_path.read_text(encoding="utf-8"))
    assert second["new_story_count"] == 0
    assert second["duplicate_match_count"] == 2
    assert updated["editorial_status"] == "reviewed"
    assert updated["reviewer_id"] == "editor-1"
    assert updated["positive_counterweights"] == [
        {"description": "Verified volunteer response"}
    ]
    assert len(updated["query_matches"]) == 2

    errors = validate_crisis_watch(tmp_path)
    assert errors == []


def test_validator_rejects_scores_on_unreviewed_story(tmp_path: Path):
    story_dir = tmp_path / "stories"
    story_dir.mkdir()
    story = normalize_article(
        {
            "url": "https://news.example.org/story",
            "title": "A regional story",
            "seendate": "20261225T120000Z",
            "domain": "news.example.org",
            "sourcecountry": "US",
            "language": "English",
        },
        region="South",
        theme="hard_story",
        state_codes=["AL"],
        collected_at=datetime(2026, 12, 25, 12, 30, tzinfo=timezone.utc),
    )
    story["numeric_scores"] = {"financial": 88}
    (story_dir / f"{story['story_id']}.json").write_text(
        json.dumps(story),
        encoding="utf-8",
    )

    errors = validate_crisis_watch(tmp_path)
    assert any("unreviewed story contains numeric scores" in error for error in errors)



def test_database_publisher_exports_only_provenance_fields(tmp_path: Path):
    article = {
        "url": "https://news.example.org/story",
        "title": "Community recovery program opens",
        "seendate": "20261225T120000Z",
        "domain": "news.example.org",
        "sourcecountry": "US",
        "language": "English",
    }
    ingest_articles(
        tmp_path,
        [(article, "Midwest", "positive_opportunity", ["IL", "IN"])],
        now=datetime(2026, 12, 25, 12, 30, tzinfo=timezone.utc),
    )

    batch = build_import_batch(tmp_path)

    assert len(batch) == 1
    assert batch[0]["story_id"]
    assert batch[0]["source_url"] == "https://news.example.org/story"
    assert batch[0]["geographic_attribution"] == "regional_query_match_only"
    assert "numeric_scores" not in batch[0]
    assert "impact_dimensions" not in batch[0]
