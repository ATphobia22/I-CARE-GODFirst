"""API tests for the iCARE backend. Live upstreams are mocked — no test
depends on live NWS/USGS."""

import os
import tempfile

os.environ["DATABASE_URL"] = "sqlite:///" + os.path.join(tempfile.mkdtemp(), "test.db")
os.environ["ADMIN_TOKEN"] = "test-token"
os.environ["CORS_ORIGINS"] = "http://localhost:8000,http://127.0.0.1:8000"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from backend.app.db import Base, SessionLocal, engine  # noqa: E402
from backend.app.main import app  # noqa: E402
from backend.app.models import (  # noqa: E402
    Beacon,
    Business,
    Case,
    County,
    Directory,
    Grant,
    Proposal,
    Town,
)
from backend.app.routers import admin as admin_router  # noqa: E402
from backend.app.services import live as live_service  # noqa: E402

client = TestClient(app)


@pytest.fixture(scope="module", autouse=True)
def seed_db():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    db.add_all(
        [
            Beacon(
                name="River Bend Food Pantry",
                category="Food & Provision",
                town="Mt Vernon",
                state="IN",
                zip="47620",
                county="Posey",
                lat=37.936,
                lng=-87.893,
                phone="(812) 838-3841",
                description="Food pantry.",
                verified=True,
                as_of="2026-11-28",
            ),
            Beacon(
                name="Hands of Compassion",
                category="Housing & Aid",
                town="Carmi",
                state="IL",
                zip="62821",
                county="White",
                lat=38.094,
                lng=-88.166,
                description="Outreach.",
                verified=False,
            ),
            Directory(
                name="Albion Free Methodist Church",
                category="Churches",
                subcategory="Free Methodist church",
                county="Edwards",
                state="IL",
                town="Albion",
                address="118 S 7th St",
                phone="(618) 445-3962",
                website="https://albionfreemethodist.org",
                source_name="Albion Free Methodist Church",
                source_url="https://albionfreemethodist.org",
                status="verified",
                verified_on="2026-11-28",
                in_icare_already=False,
                notes="Free Methodist congregation.",
            ),
            Directory(
                name="Unverified Chapel",
                category="Churches",
                county="Posey",
                state="IN",
                town="Mt Vernon",
                status="unverified",
                verified_on=None,
                in_icare_already=False,
            ),
            Directory(
                name="Posey Pantry",
                category="Food & Provision",
                county="Posey",
                state="IN",
                town="Mt Vernon",
                status="verified",
                verified_on="2026-11-28",
                in_icare_already=True,
            ),
            Town(
                name="Mt Vernon",
                state="IN",
                county="Posey",
                nearest_beacon_miles=0.5,
                within10=True,
            ),
            County(
                county="Posey",
                state="IN",
                seat="Mt Vernon",
                url="https://www.poseycountyin.gov/",
                hazard="Flood",
                doing_json='["Rave Alert"]',
                needs_json='["Shelters"]',
            ),
            Grant(
                name="Test Grant",
                agency="FEMA",
                jurisdiction="Federal",
                category="Mitigation",
                who="Local government",
                detail="x",
                url="https://www.fema.gov/",
            ),
            Business(
                name="Test Business",
                kind="Grocery",
                orientation="local",
                town="Mt Vernon",
                state="IN",
                offers="food",
                dims_json='{"a": 1}',
                lighthouse=True,
                avg=4.0,
                verdict="strong",
                assessment_as_of="2026-11",
                verification_status="historical_snapshot_unverified",
            ),
            Case(
                title="Test Case",
                period="1930s",
                gi_score=1.5,
                risk="high",
                anchor="a",
                diagnosis="d",
            ),
            Proposal(
                town="Mt Vernon", county="Posey", concept="Hub", model="Franchise", why="because"
            ),
        ]
    )
    db.commit()
    db.close()
    yield
    Base.metadata.drop_all(bind=engine)


def test_health():
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok", "service": "icare-api", "version": "0.1.0"}


def test_ready():
    r = client.get("/ready")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ready"
    assert body["database"] == "ok"
    assert body["counts"]["beacons"] == 2
    assert body["counts"]["directories"] == 3


def test_beacons_list_and_filters():
    r = client.get("/api/beacons?limit=2")
    assert r.status_code == 200
    body = r.json()
    assert body["total"] == 2 and body["limit"] == 2 and len(body["items"]) == 2
    r = client.get("/api/beacons?county=Posey")
    assert r.json()["total"] == 1
    r = client.get("/api/beacons?q=Compassion")
    assert r.json()["total"] == 1
    r = client.get("/api/beacons?limit=1&offset=1")
    assert len(r.json()["items"]) == 1
    beacon_id = client.get("/api/beacons").json()["items"][0]["id"]
    r = client.get(f"/api/beacons/{beacon_id}")
    assert r.status_code == 200
    assert client.get("/api/beacons/999999").status_code == 404


def test_directories_filters_and_facets():
    r = client.get("/api/directories?county=Edwards")
    body = r.json()
    assert body["total"] == 1
    assert body["items"][0]["name"] == "Albion Free Methodist Church"
    # facets present, include Edwards county
    assert "Edwards" in body["facets"]["counties"]
    assert "Albion" in body["facets"]["towns"]
    assert "Churches" in body["facets"]["categories"]

    r = client.get("/api/directories?verified=true")
    assert r.json()["total"] == 2
    r = client.get("/api/directories?verified_only=1")
    assert r.json()["total"] == 2, "verified_only=1 must alias verified=true"
    r = client.get("/api/directories?verified=false")
    body = r.json()
    assert body["total"] == 1
    assert body["items"][0]["name"] == "Unverified Chapel"
    assert body["items"][0]["verified"] is False

    r = client.get("/api/directories?q=Pantry")
    assert r.json()["total"] == 1
    r = client.get("/api/directories?limit=1&offset=2")
    body = r.json()
    assert body["total"] == 3 and len(body["items"]) == 1
    r = client.get("/api/directories?in_icare=true")
    assert r.json()["total"] == 1


def test_reference_endpoints():
    for path, total in [
        ("/api/towns", 1),
        ("/api/counties", 1),
        ("/api/grants", 1),
        ("/api/businesses", 1),
        ("/api/cases", 1),
        ("/api/proposals", 1),
    ]:
        r = client.get(path)
        assert r.status_code == 200, path
        assert r.json()["total"] == total, path
    r = client.get("/api/sources")
    assert r.status_code == 200
    by_dataset = {s["dataset"]: s for s in r.json()["items"]}
    assert by_dataset["directories"]["count"] == 3
    assert by_dataset["beacons"]["count"] == 2



def test_lighthouse_assessments_have_explicit_editorial_scope_and_five_dimensions():
    response = client.get("/api/lighthouse/assessments?state=IN")
    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 1
    assessment = body["items"][0]
    assert assessment["name"] == "Test Business"
    assert assessment["state"] == "IN"
    assert assessment["assessment_scope"] == "public_offer_editorial_assessment"
    assert assessment["source_dataset"] == "data/seed/businesses.json"
    assert set(assessment["dimensions"]) == {
        "financial",
        "psychological",
        "physical",
        "vocational",
        "spiritual",
    }
    assert assessment["assessment_status"] == "incomplete_legacy_record"
    assert assessment["dimensions"]["financial"] is None
    assert assessment["lighthouse_score"] is None
    assert assessment["net_score"] == 4.0
    assert assessment["net_verdict"] == "strong"
    assert client.get("/api/lighthouse/assessments?state=ZZ").json()["total"] == 0


def test_live_river_mocked(monkeypatch):
    async def fake_river(town=None):
        return {
            "as_of": "2026-11-28T00:00:00+00:00",
            "town": town,
            "gauges": [
                {
                    "site": "03377500",
                    "label": "Mt Carmel, IL (Wabash River)",
                    "town": "Mt Carmel",
                    "towns": ["Mt Carmel", "Mount Vernon"],
                    "stage_ft": 12.5,
                    "flood_stage_ft": 35.0,
                    "status": "ok",
                    "source_url": "https://waterservices.usgs.gov/nwis/iv/",
                },
                {
                    "site": "03322000",
                    "label": "Evansville, IN (Ohio River)",
                    "town": "Evansville",
                    "towns": ["Evansville"],
                    "stage_ft": None,
                    "flood_stage_ft": 42.0,
                    "status": "degraded",
                    "error": "upstream unavailable",
                    "source_url": "https://waterservices.usgs.gov/nwis/iv/",
                },
            ],
            "degraded": ["03322000"],
        }

    monkeypatch.setattr(live_service, "get_river_data", fake_river)
    r = client.get("/api/live/river")
    assert r.status_code == 200
    body = r.json()
    assert body["degraded"] == ["03322000"]
    assert body["gauges"][0]["stage_ft"] == 12.5
    assert body["gauges"][1]["status"] == "degraded"


def test_live_river_unknown_town(monkeypatch):
    async def fake_river(town=None):
        raise ValueError("unknown town 'Nowhere'; valid towns: Mount Vernon, Evansville")

    monkeypatch.setattr(live_service, "get_river_data", fake_river)
    r = client.get("/api/live/river?town=Nowhere")
    assert r.status_code == 400
    assert r.json()["error"]["code"] == "invalid_town"


def test_live_weather_mocked_degraded(monkeypatch):
    async def fake_weather(lat, lon):
        return {
            "status": "degraded",
            "lat": lat,
            "lon": lon,
            "as_of": "2026-11-28T00:00:00+00:00",
            "error": "NWS upstream unavailable",
            "periods": [],
        }

    monkeypatch.setattr(live_service, "get_weather_data", fake_weather)
    r = client.get("/api/live/weather?lat=37.936&lon=-87.898")
    assert r.status_code == 200  # degraded is 200, never 500
    assert r.json()["status"] == "degraded"


def test_live_help_urls_match_frontend():
    r = client.get("/api/live/help")
    assert r.status_code == 200
    urls = [item["url"] for item in r.json()["items"]]
    assert "https://www.in211.org" in urls
    assert "https://greenriver211.org/" in urls
    assert "https://211illinois.org/" in urls
    assert "https://www.poseycountyin.gov/county-offices/emergency-management-agency/" in urls


def test_admin_auth():
    # Wrong token -> 401
    r = client.post("/api/admin/refresh", headers={"X-Admin-Token": "wrong"})
    assert r.status_code == 401
    assert r.json()["error"]["code"] == "unauthorized"
    # Correct token -> 200 with counts
    r = client.post("/api/admin/refresh", headers={"X-Admin-Token": "test-token"})
    assert r.status_code == 200
    assert r.json()["status"] == "refreshed"
    assert r.json()["counts"]["beacons"] == 2
    # No token configured -> 503
    old = admin_router.settings.admin_token
    admin_router.settings.admin_token = None
    try:
        r = client.post("/api/admin/refresh", headers={"X-Admin-Token": "test-token"})
        assert r.status_code == 503
        assert r.json()["error"]["code"] == "admin_disabled"
    finally:
        admin_router.settings.admin_token = old


def test_metrics_and_error_envelope():
    r = client.get("/metrics")
    assert r.status_code == 200
    body = r.json()
    assert "requests_total" in body and "errors_total" in body
    assert "usgs" in body["live_upstream"] and "nws" in body["live_upstream"]
    r = client.get("/api/nope")
    assert r.status_code == 404
    assert r.json()["error"]["code"] == "not_found"
    r = client.get("/")
    assert r.status_code == 200  # frontend present -> index.html; absent -> JSON note
    if r.headers["content-type"].startswith("application/json"):
        assert r.json()["service"] == "icare-api"
    else:
        assert "icare" in r.text.lower()

def test_positive_impact_framework_is_served_from_canonical_policy():
    response = client.get("/api/impact/framework")
    assert response.status_code == 200
    body = response.json()
    assert body["framework_id"] == "icare-godfirst-positive-community-impact"
    assert body["version"] == "1.0.0"
    assert body["guiding_principles"][0]["id"] == "love"
    assert {dimension["id"] for dimension in body["five_dimensions"]} == {
        "financial",
        "psychological_emotional",
        "physical",
        "vocational",
        "spiritual",
    }
    assert body["love_grace_mercy_registry"]["measurement_rule"].find(
        "map pin"
    ) >= 0
    assert body["governance"]["religious_identity"].find(
        "must not require religious participation"
    ) >= 0


