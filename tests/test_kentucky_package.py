"""Kentucky state-package regression checks against official Census and state sources."""
from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.services.state_packages import STATE_DATA_ROOT, load_state_package

client = TestClient(app)


def test_kentucky_package_contains_all_120_unique_counties():
    package = load_state_package(STATE_DATA_ROOT, "KY")
    counties = package["counties"]
    geoids = {county["geoid"] for county in counties}

    assert package["state"]["state_fips"] == "21"
    assert package["state"]["county_count"] == 120
    assert len(counties) == 120
    assert len(geoids) == 120
    assert all(geoid.startswith("21") for geoid in geoids)
    assert "21001" in geoids
    assert "21067" in geoids
    assert "21111" in geoids
    assert "21145" in geoids
    assert "21239" in geoids


def test_kentucky_package_documents_official_resource_and_access_sources():
    package = load_state_package(STATE_DATA_ROOT, "KY")
    sources = {source["name"]: source for source in package["sources"]}

    assert "KyGovMaps — Open GIS Data Portal" in sources
    assert "Kentucky Public Health Data Resource Guide (2025)" in sources
    assert "Kentucky Emergency Management — Area Offices and County Coordination" in sources
    assert "Kentucky 211 — Statewide Community Resource Directory" in sources
    assert "no bulk export or API integration" in sources[
        "Kentucky 211 — Statewide Community Resource Directory"
    ]["refresh"]
    assert "Open Records Request" in sources[
        "Kentucky Public Service Commission — Maps and GIS Data"
    ]["refresh"]


def test_kentucky_package_api_returns_vintage_and_source_catalog():
    response = client.get("/api/usa/state/KY/package")

    assert response.status_code == 200
    body = response.json()
    assert body["state"]["county_count"] == 120
    assert body["state"]["vintage"] == "BAS27"
    assert body["data_status"] == "official_reference_snapshot"
