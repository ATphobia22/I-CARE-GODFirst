"""Indiana state-package regression checks against the official Census vintage."""
from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.services.state_packages import STATE_DATA_ROOT, load_state_package

client = TestClient(app)


def test_indiana_package_contains_all_92_unique_counties():
    package = load_state_package(STATE_DATA_ROOT, "IN")
    counties = package["counties"]
    geoids = {county["geoid"] for county in counties}

    assert package["state"]["state_fips"] == "18"
    assert package["state"]["county_count"] == 92
    assert len(counties) == 92
    assert len(geoids) == 92
    assert all(geoid.startswith("18") for geoid in geoids)
    assert "18005" in geoids
    assert "18097" in geoids
    assert "18129" in geoids
    assert "18163" in geoids


def test_indiana_package_includes_authoritative_state_sources():
    package = load_state_package(STATE_DATA_ROOT, "IN")
    source_names = {source["name"] for source in package["sources"]}

    assert "U.S. Census Bureau TIGERweb — Indiana counties" in source_names
    assert "IndianaMap — Geospatial Open Data Portal" in source_names
    assert "Indiana FSSA — Indiana 211" in source_names
    assert "Indiana Management Performance Hub — Data Catalog" in source_names
    assert "Indiana Transparency Portal — Federal Funding Expenditures" in source_names
    assert "Indiana Counties Directory — County Information Map" in source_names
    assert "Indiana Supreme Court — Directory of Courts and Clerks" in source_names


def test_indiana_package_api_marks_snapshot_and_coverage_limitations():
    response = client.get("/api/usa/state/IN/package")

    assert response.status_code == 200
    body = response.json()
    assert body["data_status"] == "official_reference_snapshot"
    assert body["state"]["county_count"] == 92
    assert "do not establish facility presence" in body["coverage_notice"]
