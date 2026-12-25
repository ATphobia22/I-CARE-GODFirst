"""Tests for imported and independently reviewed Crisis Watch story scorecards."""

import os
import tempfile

os.environ["DATABASE_URL"] = "sqlite:///" + os.path.join(
    tempfile.mkdtemp(), "crisis-api-test.db"
)
os.environ["ADMIN_TOKEN"] = "test-token"
os.environ["CORS_ORIGINS"] = "http://localhost:8000"

import pytest
from fastapi.testclient import TestClient

from backend.app.db import Base, SessionLocal, engine
from backend.app.main import app
from backend.app.models import (
    AuditEvent,
    CrisisStory,
    CrisisStoryReview,
    Tenant,
    TenantCredential,
)

client = TestClient(app)
STORY_ID = "0123456789abcdef01234567"


@pytest.fixture(autouse=True)
def isolated_crisis_database():
    Base.metadata.create_all(bind=engine)
    yield
    db = SessionLocal()
    for model in (CrisisStoryReview, CrisisStory, TenantCredential, AuditEvent, Tenant):
        db.query(model).delete()
    db.commit()
    db.close()


def create_editor(reviewer_id: str) -> str:
    response = client.post(
        "/api/admin/tenants/public/credentials",
        headers={"X-Admin-Token": "test-token"},
        json={"reviewer_id": reviewer_id, "role": "editor"},
    )
    assert response.status_code == 201, response.text
    return response.json()["token"]


def story_payload() -> dict:
    return {
        "story_id": STORY_ID,
        "source_url": "https://news.example.org/community-recovery",
        "publisher_domain": "news.example.org",
        "headline": "County volunteers open a new community recovery center",
        "published_at_utc": "2026-12-25T12:00:00Z",
        "region": "Midwest",
        "search_theme": "positive_opportunity",
        "query_state_codes": ["IN", "IL"],
        "geographic_attribution": "regional_query_match_only",
        "last_seen_at_utc": "2026-12-25T12:30:00Z",
        "query_matches": [
            {"region": "Midwest", "theme": "positive_opportunity"}
        ],
    }


def review_payload() -> dict:
    evidence = (
        "The original publisher's article and the named organization's official "
        "public notice substantiate this dimension assessment."
    )
    return {
        "decision": "approve",
        "impact_dimensions": {
            "financial": {"impact_level": "moderate", "evidence": evidence},
            "psychological_emotional": {"impact_level": "high", "evidence": evidence},
            "physical": {"impact_level": "moderate", "evidence": evidence},
            "vocational": {"impact_level": "high", "evidence": evidence},
            "spiritual": {"impact_level": "unknown", "evidence": evidence},
        },
        "planning_horizons": {
            "immediate_24_72h": (
                "Identify who needs immediate support and which verified local "
                "resources can respond."
            ),
            "long_term": (
                "Track access to stable work, health support, and community "
                "services over the next year."
            ),
            "generational_echo": (
                "Consider whether children experience greater safety, trust, "
                "belonging, and opportunity."
            ),
        },
        "positive_counterweights": [
            {
                "description": (
                    "Verified local volunteer response and a new community "
                    "recovery center."
                ),
                "source_url": "https://news.example.org/community-recovery",
            }
        ],
        "positive_counterweight_scan_completed": True,
        "forgiveness_principle_acknowledged": True,
        "accountability_context": (
            "Describe responsibility and repair without reducing a person "
            "to one mistake."
        ),
        "evidence_urls": [
            "https://news.example.org/community-recovery",
            "https://example.org/official-notice",
        ],
        "rationale": (
            "The article was checked against primary evidence and reviewed "
            "across all five dimensions and three horizons."
        ),
    }


def test_crisis_story_requires_two_distinct_editor_reviews_before_publication():
    imported = client.post(
        "/api/admin/crisis-watch/import",
        headers={"X-Admin-Token": "test-token"},
        json={"stories": [story_payload()]},
    )
    assert imported.status_code == 200, imported.text
    assert imported.json()["created"] == 1

    editor_one = create_editor("editor-one")
    editor_two = create_editor("editor-two")
    inbox = client.get(
        "/api/crisis-watch/inbox",
        headers={"Authorization": f"Bearer {editor_one}"},
    )
    assert inbox.status_code == 200
    assert inbox.json()["total"] == 1
    assert inbox.json()["items"][0]["editorial_status"] == "pending_editorial_review"

    review_path = f"/api/crisis-watch/stories/{STORY_ID}/reviews"
    first = client.post(
        review_path,
        headers={"Authorization": f"Bearer {editor_one}"},
        json=review_payload(),
    )
    assert first.status_code == 200, first.text
    assert first.json()["editorial_status"] == "awaiting_independent_review"
    assert client.get("/api/crisis-watch/stories").json()["total"] == 0

    second = client.post(
        review_path,
        headers={"Authorization": f"Bearer {editor_two}"},
        json=review_payload(),
    )
    assert second.status_code == 200, second.text
    assert second.json()["editorial_status"] == "published"

    public = client.get("/api/crisis-watch/stories")
    assert public.status_code == 200
    assert public.json()["total"] == 1
    published = public.json()["items"][0]
    assert published["review_count"] == 2
    assert len(published["editorial_reviews"]) == 2
    for review in published["editorial_reviews"]:
        assert set(review["impact_dimensions"]) == {
            "financial",
            "psychological_emotional",
            "physical",
            "vocational",
            "spiritual",
        }
        assert set(review["planning_horizons"]) == {
            "immediate_24_72h",
            "long_term",
            "generational_echo",
        }
        assert review["positive_counterweight_scan_completed"] is True
        assert review["forgiveness_principle_acknowledged"] is True
        assert "numeric_scores" not in review
    assert "numeric_scores" not in published


def test_crisis_story_duplicate_editor_review_is_rejected():
    imported = client.post(
        "/api/admin/crisis-watch/import",
        headers={"X-Admin-Token": "test-token"},
        json={"stories": [story_payload()]},
    )
    assert imported.status_code == 200
    editor = create_editor("same-editor")
    path = f"/api/crisis-watch/stories/{STORY_ID}/reviews"
    first = client.post(
        path,
        headers={"Authorization": f"Bearer {editor}"},
        json=review_payload(),
    )
    assert first.status_code == 200
    duplicate = client.post(
        path,
        headers={"Authorization": f"Bearer {editor}"},
        json=review_payload(),
    )
    assert duplicate.status_code == 409


def test_crisis_story_import_and_review_are_tenant_scoped():
    imported = client.post(
        "/api/admin/crisis-watch/import",
        headers={"X-Admin-Token": "test-token"},
        json={"stories": [story_payload()]},
    )
    assert imported.status_code == 200

    other_tenant = client.post(
        "/api/admin/tenants",
        headers={"X-Admin-Token": "test-token"},
        json={"name": "Other News Tenant", "slug": "other-news-tenant"},
    )
    assert other_tenant.status_code == 201
    credential = client.post(
        f"/api/admin/tenants/{other_tenant.json()['tenant_id']}/credentials",
        headers={"X-Admin-Token": "test-token"},
        json={"reviewer_id": "outside-editor", "role": "editor"},
    )
    assert credential.status_code == 201

    inbox = client.get(
        "/api/crisis-watch/inbox",
        headers={"Authorization": f"Bearer {credential.json()['token']}"},
    )
    assert inbox.status_code == 200
    assert inbox.json()["total"] == 0

    review = client.post(
        f"/api/crisis-watch/stories/{STORY_ID}/reviews",
        headers={"Authorization": f"Bearer {credential.json()['token']}"},
        json=review_payload(),
    )
    assert review.status_code == 404
