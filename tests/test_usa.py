"""Tests for official national data adapters; upstream network is isolated."""
from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.routers import usa

client = TestClient(app)


def test_national_source_registry_identifies_official_sources():
    response = client.get("/api/usa/sources")
    assert response.status_code == 200
    body = response.json()
    assert any(item["name"] == "U.S. Census Bureau TIGERweb" for item in body["sources"])
    assert "No jurisdiction is a confirmed service gap" in body["coverage_policy"]


def test_county_endpoint_rejects_invalid_fips():
    response = client.get("/api/usa/counties?state_fips=Indiana")
    assert response.status_code == 422


def test_county_endpoint_rejects_non_state_fips():
    response = client.get("/api/usa/counties?state_fips=72")
    assert response.status_code == 422
    dc_response = client.get("/api/usa/counties?state_fips=11")
    assert dc_response.status_code == 422


def test_funding_search_rejects_short_keywords():
    response = client.get("/api/usa/funding/search?keyword=x")
    assert response.status_code == 422


def test_cache_refresh_requires_admin_token():
    response = client.post("/api/usa/cache/refresh")
    assert response.status_code in (401, 503)


def test_cache_refresh_clears_cached_items(monkeypatch):
    monkeypatch.setattr(usa.settings, "admin_token", "test-token")
    usa._store("test-entry", {"ok": True})
    response = client.post("/api/usa/cache/refresh", headers={"X-Admin-Token": "test-token"})
    assert response.status_code == 200
    assert response.json()["invalidated_entries"] >= 1
    assert usa._cached("test-entry") is None


def test_national_routes_are_registered():
    paths = set(client.get("/openapi.json").json()["paths"])
    assert "/api/usa/states" in paths
    assert "/api/usa/counties" in paths
    assert "/api/usa/funding/search" in paths



def test_state_directory_is_exactly_50_states_and_excludes_dc(monkeypatch):
    async def fake_census_query(layer, where, fields):
        return {
            "features": [
                {
                    "attributes": {
                        "GEOID": f"{fips}000",
                        "STATE": fips,
                        "NAME": f"State {fips}",
                    }
                }
                for fips in usa.STATE_FIPS
            ]
        }

    usa._cache.pop("states", None)
    monkeypatch.setattr(usa, "_census_query", fake_census_query)
    response = client.get("/api/usa/states")

    assert response.status_code == 200
    assert response.json()["total"] == 50
    assert all(item["state_fips"] != "11" for item in response.json()["items"])
    usa._cache.pop("states", None)

def test_research_ledger_endpoint_exposes_durable_state_and_source_registry():
    response = client.get("/api/usa/research/ledger")
    assert response.status_code == 200
    body = response.json()
    assert body["registry_id"] == "icare-godfirst-usa-source-ledger"
    assert len(body["state_coverage"]) == 50
    assert len(body["source_records"]) >= 30
    assert len(body["funding_opportunities"]) >= 4
    discoveries = body["entity_discoveries"]
    assert len(discoveries) == 19
    assert all("provider_ref" not in item for item in discoveries)
    assert all(
        item.get("assessment_name")
        and isinstance(item.get("latitude"), (int, float))
        and isinstance(item.get("longitude"), (int, float))
        and item.get("mapbox_id")
        for item in discoveries
    )
    scored = [item for item in discoveries if item.get("assessment_source_id")]
    pending = [
        item
        for item in discoveries
        if item.get("candidate_status") == "pending_editorial_assessment"
    ]
    assert len(scored) == 12
    assert len(pending) == 7
    assert all(item.get("lighthouse_score") is None for item in pending)
    assert body["audit_events"]


