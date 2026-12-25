"""Wisconsin state-package regression checks against official Census and state sources."""
from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.services.state_packages import STATE_DATA_ROOT, load_state_package

client = TestClient(app)


def test_wisconsin_package_contains_all_72_unique_counties():
    package = load_state_package(STATE_DATA_ROOT, "WI")
    counties = package["counties"]
    geoids = {county["geoid"] for county in counties}

    assert package["state"]["state_fips"] == "55"
    assert package["state"]["county_count"] == 72
    assert len(counties) == 72
    assert len(geoids) == 72
    assert all(geoid.startswith("55") for geoid in geoids)
    assert "55001" in geoids
    assert "55025" in geoids
    assert "55078" in geoids
    assert "55079" in geoids
    assert "55133" in geoids
    assert "55141" in geoids


def test_wisconsin_package_documents_health_and_211_jurisdiction_limits():
    package = load_state_package(STATE_DATA_ROOT, "WI")
    sources = {source["name"]: source for source in package["sources"]}

    assert "Wisconsin Department of Health Services — Open Spatial Data Portal" in sources
    assert "Wisconsin DHS — Local Public Health Departments" in sources
    assert "Wisconsin DHS — WISH County and Local Health Department Statistics" in sources
    assert "211 Wisconsin — Statewide Community Resource Directory" in sources
    assert "some local health department jurisdictions cover only a portion of a county" in (
        package["state"]["scope"] + " " + package["sources"][5]["purpose"]
    ) or "Some LHD jurisdictions cover only a portion of a county" in (
        package["state"]["scope"] + " " + package["sources"][5]["refresh"]
    )


def test_wisconsin_package_api_returns_vintage_and_source_catalog():
    response = client.get("/api/usa/state/WI/package")

    assert response.status_code == 200
    body = response.json()
    assert body["state"]["county_count"] == 72
    assert body["state"]["vintage"] == "BAS27"
    assert body["data_status"] == "official_reference_snapshot"
