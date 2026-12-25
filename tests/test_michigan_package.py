"""Michigan state-package regression checks against official Census and state sources."""
from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.services.state_packages import STATE_DATA_ROOT, load_state_package

client = TestClient(app)


def test_michigan_package_contains_all_83_unique_counties():
    package = load_state_package(STATE_DATA_ROOT, "MI")
    counties = package["counties"]
    geoids = {county["geoid"] for county in counties}

    assert package["state"]["state_fips"] == "26"
    assert package["state"]["county_count"] == 83
    assert len(counties) == 83
    assert len(geoids) == 83
    assert all(geoid.startswith("26") for geoid in geoids)
    assert "26001" in geoids
    assert "26021" in geoids
    assert "26049" in geoids
    assert "26065" in geoids
    assert "26163" in geoids
    assert "26165" in geoids


def test_michigan_package_documents_open_data_and_emergency_sources():
    package = load_state_package(STATE_DATA_ROOT, "MI")
    sources = {source["name"]: source for source in package["sources"]}

    assert "Michigan Open Data Portal" in sources
    assert "Michigan Geographic Framework — Boundaries and MGF Data Hub" in sources
    assert "Michigan 211 — Statewide Resource Directory" in sources
    assert "Michigan State Police — Local Emergency Management Programs" in sources
    assert "service-provider transition" in sources["Michigan Open Data Portal"]["refresh"]
    assert "no provider API or bulk data license" in sources[
        "Michigan 211 — Statewide Resource Directory"
    ]["refresh"]


def test_michigan_package_api_returns_vintage_and_source_catalog():
    response = client.get("/api/usa/state/MI/package")

    assert response.status_code == 200
    body = response.json()
    assert body["state"]["county_count"] == 83
    assert body["state"]["vintage"] == "BAS27"
    assert body["data_status"] == "official_reference_snapshot"
