"""Iowa state-package regression checks against official Census and state sources."""
from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.services.state_packages import STATE_DATA_ROOT, load_state_package

client = TestClient(app)


def test_iowa_package_contains_all_99_unique_counties():
    package = load_state_package(STATE_DATA_ROOT, "IA")
    counties = package["counties"]
    geoids = {county["geoid"] for county in counties}

    assert package["state"]["state_fips"] == "19"
    assert package["state"]["county_count"] == 99
    assert len(counties) == 99
    assert len(geoids) == 99
    assert all(geoid.startswith("19") for geoid in geoids)
    assert "19001" in geoids
    assert "19013" in geoids
    assert "19153" in geoids
    assert "19163" in geoids
    assert "19169" in geoids
    assert "19193" in geoids
    assert "19197" in geoids


def test_iowa_package_documents_platform_and_coverage_changes():
    package = load_state_package(STATE_DATA_ROOT, "IA")
    sources = {source["name"]: source for source in package["sources"]}

    assert "Iowa Data Hub — Statewide Open Data Catalog" in sources
    assert (
        "Google-hosted platform"
        in sources["Iowa Data Hub — Statewide Open Data Catalog"]["refresh"]
    )
    assert (
        "Iowa Homeland Security and Emergency Management — County Emergency Management"
        in sources
    )
    assert "211 Iowa — Statewide Community Resource Directory" in sources
    assert "95 counties" in sources["211 Iowa — Statewide Community Resource Directory"]["refresh"]
    assert (
        "79 counties"
        in sources["Iowa 511 — Traveler Information and County Road Closures"]["refresh"]
    )


def test_iowa_package_api_returns_vintage_and_source_catalog():
    response = client.get("/api/usa/state/IA/package")

    assert response.status_code == 200
    body = response.json()
    assert body["state"]["county_count"] == 99
    assert body["state"]["vintage"] == "BAS27"
    assert body["data_status"] == "official_reference_snapshot"
