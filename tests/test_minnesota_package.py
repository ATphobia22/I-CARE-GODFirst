"""Minnesota state-package regression checks against official Census and state sources."""
from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.services.state_packages import STATE_DATA_ROOT, load_state_package

client = TestClient(app)


def test_minnesota_package_contains_all_87_unique_counties():
    package = load_state_package(STATE_DATA_ROOT, "MN")
    counties = package["counties"]
    geoids = {county["geoid"] for county in counties}

    assert package["state"]["state_fips"] == "27"
    assert package["state"]["county_count"] == 87
    assert len(counties) == 87
    assert len(geoids) == 87
    assert all(geoid.startswith("27") for geoid in geoids)
    assert "27001" in geoids
    assert "27053" in geoids
    assert "27123" in geoids
    assert "27137" in geoids
    assert "27163" in geoids
    assert "27173" in geoids


def test_minnesota_package_documents_privacy_and_partial_coverage():
    package = load_state_package(STATE_DATA_ROOT, "MN")
    sources = {source["name"]: source for source in package["sources"]}

    assert "Minnesota Public Health Data Access Portal" in sources
    assert "United Way 211 Minnesota — Statewide Community Resource Directory" in sources
    assert "Minnesota Emergency Service Zones — Opt-in County GIS Compilation" in sources
    assert "60 counties" in sources[
        "Minnesota Emergency Service Zones — Opt-in County GIS Compilation"
    ]["refresh"]
    assert "suppressed or aggregated to protect privacy" in sources[
        "Minnesota Public Health Data Access Portal"
    ]["refresh"]


def test_minnesota_package_api_returns_vintage_and_source_catalog():
    response = client.get("/api/usa/state/MN/package")

    assert response.status_code == 200
    body = response.json()
    assert body["state"]["county_count"] == 87
    assert body["state"]["vintage"] == "BAS27"
    assert body["data_status"] == "official_reference_snapshot"
