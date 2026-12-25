"""Ohio state-package regression checks against official Census and state sources."""
from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.services.state_packages import STATE_DATA_ROOT, load_state_package

client = TestClient(app)


def test_ohio_package_contains_all_88_unique_counties():
    package = load_state_package(STATE_DATA_ROOT, "OH")
    counties = package["counties"]
    geoids = {county["geoid"] for county in counties}

    assert package["state"]["state_fips"] == "39"
    assert package["state"]["county_count"] == 88
    assert len(counties) == 88
    assert len(geoids) == 88
    assert all(geoid.startswith("39") for geoid in geoids)
    assert "39001" in geoids
    assert "39035" in geoids
    assert "39049" in geoids
    assert "39061" in geoids
    assert "39175" in geoids


def test_ohio_package_documents_health_and_emergency_sources():
    package = load_state_package(STATE_DATA_ROOT, "OH")
    sources = {source["name"]: source for source in package["sources"]}

    assert "Ohio Geospatial Open Data — GEOhio" in sources
    assert "Ohio Department of Health — Find Local Health Departments" in sources
    assert "Ohio 211 — Statewide Community Resource Directory and Data Dashboard" in sources
    assert "Ohio Emergency Management Agency — County Emergency Management" in sources
    onesource = sources["Ohio Department of Health — OneSource Dataset"]
    assert onesource["source_type"] == "state_primary_restricted"
    assert "requires login and access approval" in onesource["refresh"]


def test_ohio_package_api_returns_vintage_and_source_catalog():
    response = client.get("/api/usa/state/OH/package")

    assert response.status_code == 200
    body = response.json()
    assert body["state"]["county_count"] == 88
    assert body["state"]["vintage"] == "BAS27"
    assert body["data_status"] == "official_reference_snapshot"
