"""Illinois state-package regression checks against official Census and state sources."""
from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.services.state_packages import STATE_DATA_ROOT, load_state_package

client = TestClient(app)


def test_illinois_package_contains_all_102_unique_counties():
    package = load_state_package(STATE_DATA_ROOT, "IL")
    counties = package["counties"]
    geoids = {county["geoid"] for county in counties}

    assert package["state"]["state_fips"] == "17"
    assert package["state"]["county_count"] == 102
    assert len(counties) == 102
    assert len(geoids) == 102
    assert all(geoid.startswith("17") for geoid in geoids)
    assert "17031" in geoids
    assert "17097" in geoids
    assert "17197" in geoids
    assert "17203" in geoids


def test_illinois_package_documents_source_access_boundaries():
    package = load_state_package(STATE_DATA_ROOT, "IL")
    sources = {source["name"]: source for source in package["sources"]}

    assert "Illinois Open Data Portal" in sources
    assert "Illinois Department of Public Health — Public Health Community Map" in sources
    assert (
        "Illinois Emergency Management Agency and Office of Homeland Security — "
        "Emergency Operations Plan"
        in sources
    )
    assert (
        "annual paid subscription"
        in sources["211 Illinois — Directory Management and API Access"]["purpose"]
    )
    assert "Illinois Department of Public Health — IQuery" in sources
    assert "Illinois Department of Public Health — Illinois Disease Surveillance System" in sources


def test_illinois_package_api_returns_vintage_and_source_catalog():
    response = client.get("/api/usa/state/IL/package")

    assert response.status_code == 200
    body = response.json()
    assert body["state"]["county_count"] == 102
    assert body["state"]["vintage"] == "BAS27"
    assert body["data_status"] == "official_reference_snapshot"
