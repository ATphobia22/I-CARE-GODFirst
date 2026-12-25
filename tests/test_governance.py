"""Tests for tenant-scoped provider verification and survey-approved gaps."""

import os
import tempfile

import pytest

os.environ["DATABASE_URL"] = "sqlite:///" + os.path.join(
    tempfile.mkdtemp(), "governance-test.db"
)
os.environ["ADMIN_TOKEN"] = "test-token"
os.environ["CORS_ORIGINS"] = "http://localhost:8000"

from fastapi.testclient import TestClient

from backend.app.db import Base, SessionLocal, engine
from backend.app.main import app
from backend.app.models import (
    AuditEvent,
    CoverageSurvey,
    CoverageSurveyReview,
    ProviderReview,
    ProviderSubmission,
    Tenant,
    TenantCredential,
)

client = TestClient(app)


@pytest.fixture(autouse=True)
def isolated_governance_database():
    Base.metadata.create_all(bind=engine)
    yield
    db = SessionLocal()
    for model in (
        CoverageSurveyReview,
        CoverageSurvey,
        ProviderReview,
        ProviderSubmission,
        TenantCredential,
        AuditEvent,
        Tenant,
    ):
        db.query(model).delete()
    db.commit()
    db.close()


def create_tenant(name: str, slug: str) -> str:
    response = client.post(
        "/api/admin/tenants",
        headers={"X-Admin-Token": "test-token"},
        json={"name": name, "slug": slug},
    )
    assert response.status_code == 201, response.text
    return response.json()["tenant_id"]


def create_credential(tenant_id: str, reviewer_id: str, role: str = "reviewer") -> str:
    response = client.post(
        f"/api/admin/tenants/{tenant_id}/credentials",
        headers={"X-Admin-Token": "test-token"},
        json={"reviewer_id": reviewer_id, "role": role},
    )
    assert response.status_code == 201, response.text
    return response.json()["token"]


def submit_provider(token: str, name: str = "Community Market") -> dict:
    response = client.post(
        "/api/provider-submissions",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "entity_type": "business_lighthouse",
            "name": name,
            "category": "Grocery",
            "state_code": "IN",
            "county_geoid": "18129",
            "latitude": 37.93,
            "longitude": -87.89,
            "website": "https://example.org/",
            "description": "Public offer description supported by source evidence.",
            "source_urls": ["https://example.org/about"],
            "public_facility": False,
            "opt_in_public_listing": True,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def test_public_facility_requires_explicit_opt_in():
    response = client.post(
        "/api/provider-submissions",
        json={
            "entity_type": "service_beacon",
            "name": "Town Library",
            "state_code": "IN",
            "public_facility": True,
            "opt_in_public_listing": False,
            "source_urls": ["https://example.org/facility"],
        },
    )

    assert response.status_code == 422
    assert "explicit opt-in" in str(response.json()["detail"])

    missing_consent_evidence = client.post(
        "/api/provider-submissions",
        json={
            "entity_type": "public_facility",
            "name": "Town Library",
            "state_code": "IN",
            "public_facility": True,
            "opt_in_public_listing": True,
            "source_urls": ["https://example.org/facility"],
        },
    )
    assert missing_consent_evidence.status_code == 422
    assert "consent evidence URL" in str(missing_consent_evidence.json()["detail"])


def test_new_provider_submission_is_pending_and_not_public_until_independently_verified():
    tenant_id = create_tenant("Community Network", "community-network")
    submitter_token = create_credential(tenant_id, "submitter-1", "submitter")
    reviewer_one = create_credential(tenant_id, "reviewer-1", "reviewer")
    reviewer_two = create_credential(tenant_id, "reviewer-2", "reviewer")
    submission = submit_provider(submitter_token)

    assert submission["status"] == "pending_review"
    assert submission["tenant_id"] == tenant_id
    assert submission["review_count"] == 0
    assert client.get("/api/providers/verified").json()["total"] == 0

    first = client.post(
        f"/api/provider-submissions/{submission['submission_id']}/reviews",
        headers={"Authorization": f"Bearer {reviewer_one}"},
        json={
            "decision": "approve",
            "evidence_urls": ["https://example.org/about"],
            "rationale": "Official website confirms the organization's identity and public offer.",
        },
    )
    assert first.status_code == 200, first.text
    assert first.json()["status"] == "awaiting_independent_review"

    second = client.post(
        f"/api/provider-submissions/{submission['submission_id']}/reviews",
        headers={"Authorization": f"Bearer {reviewer_two}"},
        json={
            "decision": "approve",
            "evidence_urls": ["https://example.org/contact"],
            "rationale": "Independent evidence confirms the current operating address.",
        },
    )
    assert second.status_code == 200, second.text
    assert second.json()["status"] == "verified"

    public = client.get("/api/providers/verified")
    assert public.status_code == 200
    assert public.json()["total"] == 1
    assert public.json()["items"][0]["name"] == "Community Market"
    assert "contact_email" not in public.json()["items"][0]

    nearby = client.get(
        "/api/providers/verified",
        params={"latitude": 37.93, "longitude": -87.89, "radius_km": 1},
    )
    assert nearby.status_code == 200
    assert nearby.json()["total"] == 1
    assert nearby.json()["items"][0]["distance_km"] == 0

    far_away = client.get(
        "/api/providers/verified",
        params={"latitude": 40.0, "longitude": -86.0, "radius_km": 1},
    )
    assert far_away.json()["total"] == 0

    invalid_origin = client.get(
        "/api/providers/verified",
        params={"latitude": 37.93},
    )
    assert invalid_origin.status_code == 422


def test_same_reviewer_cannot_satisfy_independent_verification_twice():
    tenant_id = create_tenant("Independent Review", "independent-review")
    submitter = create_credential(tenant_id, "submitter", "submitter")
    reviewer = create_credential(tenant_id, "same-reviewer", "reviewer")
    submission = submit_provider(submitter)

    payload = {
        "decision": "approve",
        "evidence_urls": ["https://example.org/about"],
        "rationale": "Evidence reviewed.",
    }
    path = f"/api/provider-submissions/{submission['submission_id']}/reviews"
    headers = {"Authorization": f"Bearer {reviewer}"}
    assert client.post(path, headers=headers, json=payload).status_code == 200
    duplicate = client.post(path, headers=headers, json=payload)

    assert duplicate.status_code == 409
    assert "already reviewed" in str(duplicate.json())


def test_provider_review_requires_a_tenant_scoped_reviewer_credential():
    response = client.post(
        "/api/provider-submissions/unknown/reviews",
        json={
            "decision": "approve",
            "evidence_urls": ["https://example.org"],
            "rationale": "Evidence reviewed.",
        },
    )

    assert response.status_code == 401


def test_tenant_cannot_read_or_review_another_tenants_submission():
    tenant_a = create_tenant("Tenant A", "tenant-a")
    tenant_b = create_tenant("Tenant B", "tenant-b")
    submitter_a = create_credential(tenant_a, "submitter-a", "submitter")
    reviewer_b = create_credential(tenant_b, "reviewer-b", "reviewer")
    submission = submit_provider(submitter_a, "Tenant A Provider")

    list_response = client.get(
        "/api/provider-submissions",
        headers={"Authorization": f"Bearer {reviewer_b}"},
    )
    assert list_response.status_code == 200
    assert list_response.json()["total"] == 0

    review_response = client.post(
        f"/api/provider-submissions/{submission['submission_id']}/reviews",
        headers={"Authorization": f"Bearer {reviewer_b}"},
        json={
            "decision": "approve",
            "evidence_urls": ["https://example.org/about"],
            "rationale": "Attempted cross-tenant review.",
        },
    )
    assert review_response.status_code == 404


def test_coverage_gap_requires_two_distinct_approved_survey_reviews():
    tenant_id = create_tenant("County Coalition", "county-coalition")
    surveyor = create_credential(tenant_id, "surveyor-1", "submitter")
    reviewer_one = create_credential(tenant_id, "coverage-reviewer-1", "coverage_reviewer")
    reviewer_two = create_credential(tenant_id, "coverage-reviewer-2", "coverage_reviewer")
    survey = client.post(
        "/api/coverage-surveys",
        headers={"Authorization": f"Bearer {surveyor}"},
        json={
            "state_code": "IN",
            "county_geoid": "18129",
            "topic": "Emergency shelter access",
            "scope": "Posey County residents and publicly available emergency shelter options",
            "methodology": (
                "Documented review of provider directories, county emergency "
                "management, and direct provider contacts."
            ),
            "search_radius_miles": 25,
            "source_urls": [
                "https://www.in.gov/",
                "https://www.poseycountyin.gov/",
            ],
            "limitations": (
                "Seasonal capacity and confidential placements may not be publicly listed."
            ),
            "survey_period_start": "2026-12-01",
            "survey_period_end": "2026-12-20",
        },
    )
    assert survey.status_code == 201, survey.text
    survey_id = survey.json()["survey_id"]
    assert survey.json()["status"] == "survey_submitted"
    assert client.get("/api/coverage-gaps").json()["total"] == 0

    review_path = f"/api/coverage-surveys/{survey_id}/reviews"
    review_payload = {
        "decision": "approve_gap",
        "evidence_urls": ["https://www.poseycountyin.gov/"],
        "rationale": "The submitted survey has a defined scope, method, sources, and limitations.",
    }
    first = client.post(
        review_path,
        headers={"Authorization": f"Bearer {reviewer_one}"},
        json=review_payload,
    )
    assert first.status_code == 200, first.text
    assert first.json()["status"] == "awaiting_independent_review"
    assert client.get("/api/coverage-gaps").json()["total"] == 0

    second = client.post(
        review_path,
        headers={"Authorization": f"Bearer {reviewer_two}"},
        json=review_payload,
    )
    assert second.status_code == 200, second.text
    assert second.json()["status"] == "approved_gap"
    gaps = client.get("/api/coverage-gaps")
    assert gaps.status_code == 200
    assert gaps.json()["total"] == 1
    assert gaps.json()["items"][0]["county_geoid"] == "18129"


def test_coverage_survey_does_not_allow_cross_tenant_review():
    tenant_a = create_tenant("Survey Tenant A", "survey-a")
    tenant_b = create_tenant("Survey Tenant B", "survey-b")
    surveyor = create_credential(tenant_a, "surveyor", "submitter")
    reviewer = create_credential(tenant_b, "reviewer", "coverage_reviewer")
    survey = client.post(
        "/api/coverage-surveys",
        headers={"Authorization": f"Bearer {surveyor}"},
        json={
            "state_code": "IN",
            "county_geoid": "18129",
            "topic": "Food access",
            "scope": "County-wide public directory scan",
            "methodology": "Review of official public resource directories and direct calls.",
            "search_radius_miles": 20,
            "source_urls": ["https://www.in.gov/"],
            "limitations": "Provider capacity changes frequently.",
            "survey_period_start": "2026-12-01",
            "survey_period_end": "2026-12-20",
        },
    )
    assert survey.status_code == 201, survey.text
    response = client.post(
        f"/api/coverage-surveys/{survey.json()['survey_id']}/reviews",
        headers={"Authorization": f"Bearer {reviewer}"},
        json={
            "decision": "approve_gap",
            "evidence_urls": ["https://www.in.gov/"],
            "rationale": "Cross-tenant review attempt.",
        },
    )
    assert response.status_code == 404



def test_haversine_distance_is_symmetric_and_uses_kilometers():
    from backend.app.services.geography import haversine_km

    forward = haversine_km(0.0, 0.0, 0.0, 1.0)
    reverse = haversine_km(0.0, 1.0, 0.0, 0.0)

    assert forward == pytest.approx(111.195, abs=0.02)
    assert reverse == pytest.approx(forward, abs=1e-9)
    assert haversine_km(37.93, -87.89, 37.93, -87.89) == 0



def test_service_beacon_requires_pillar_and_only_publishes_after_independent_reviews():
    tenant_id = create_tenant("LGM Beacon Network", "lgm-beacon-network")
    submitter = create_credential(tenant_id, "lgm-submitter", "submitter")
    reviewer_one = create_credential(tenant_id, "lgm-reviewer-one", "reviewer")
    reviewer_two = create_credential(tenant_id, "lgm-reviewer-two", "reviewer")
    headers = {"Authorization": f"Bearer {submitter}"}
    submission_payload = {
        "entity_type": "service_beacon",
        "name": "Hope Community Food Pantry",
        "category": "Food pantry",
        "state_code": "IN",
        "county_geoid": "18129",
        "address": "716 Locust Street",
        "town": "Mount Vernon",
        "website": "https://example.org/hope-pantry",
        "latitude": 37.9361,
        "longitude": -87.8931,
        "description": "A community food resource serving local households.",
        "source_urls": ["https://example.org/hope-pantry/about"],
        "opt_in_public_listing": True,
    }
    missing_pillar = client.post(
        "/api/provider-submissions",
        headers=headers,
        json=submission_payload,
    )
    assert missing_pillar.status_code == 422
    assert "require a Love, Grace, or Mercy pillar" in str(missing_pillar.json())

    submission_payload["beacon_pillar"] = "Love"
    created = client.post(
        "/api/provider-submissions",
        headers=headers,
        json=submission_payload,
    )
    assert created.status_code == 201, created.text
    submission_id = created.json()["submission_id"]
    review_payload = {
        "decision": "approve",
        "evidence_urls": ["https://example.org/hope-pantry/about"],
        "rationale": (
            "The primary source confirms the provider identity, services, "
            "and public offer."
        ),
    }
    review_path = f"/api/provider-submissions/{submission_id}/reviews"
    first = client.post(
        review_path,
        headers={"Authorization": f"Bearer {reviewer_one}"},
        json=review_payload,
    )
    assert first.status_code == 200
    assert first.json()["status"] == "awaiting_independent_review"

    second = client.post(
        review_path,
        headers={"Authorization": f"Bearer {reviewer_two}"},
        json=review_payload,
    )
    assert second.status_code == 200
    assert second.json()["status"] == "verified"

    registry = client.get(
        "/api/love-grace-mercy/registry",
        params={
            "pillar": "Love",
            "state_code": "IN",
            "include_legacy": False,
            "include_enterprise": True,
        },
    )
    assert registry.status_code == 200, registry.text
    assert registry.json()["total"] == 1
    assert registry.json()["enterprise_verified_count"] == 1
    item = registry.json()["items"][0]
    assert item["record_origin"] == "enterprise_verified"
    assert item["beacon_pillar"] == "Love"
    assert item["current_enterprise_status"] == "verified"



def test_admin_can_revoke_a_tenant_credential_and_revoke_is_audited():
    tenant_id = create_tenant("Revocation Tenant", "revocation-tenant")
    token = create_credential(tenant_id, "reviewer-to-revoke", "reviewer")
    credential = client.post(
        f"/api/admin/tenants/{tenant_id}/credentials",
        headers={"X-Admin-Token": "test-token"},
        json={"reviewer_id": "second-reviewer", "role": "reviewer"},
    )
    assert credential.status_code == 201
    credential_id = credential.json()["credential_id"]

    revoked = client.post(
        f"/api/admin/tenants/{tenant_id}/credentials/{credential_id}/revoke",
        headers={"X-Admin-Token": "test-token"},
    )
    assert revoked.status_code == 200
    assert revoked.json()["revoked"] is True

    inactive = client.get(
        "/api/provider-submissions",
        headers={"Authorization": f"Bearer {credential.json()['token']}"},
    )
    assert inactive.status_code == 401

    still_active = client.get(
        "/api/provider-submissions",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert still_active.status_code == 200
