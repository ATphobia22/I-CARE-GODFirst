"""Contract tests for state-specific source packages."""
import json
from pathlib import Path

import pytest

from backend.app.services.state_packages import load_state_package


def write_package(root: Path) -> None:
    state = root / "IN"
    state.mkdir(parents=True)
    (state / "state.json").write_text(
        json.dumps(
            {
                "state_code": "IN",
                "state_fips": "18",
                "name": "Indiana",
                "vintage": "BAS27",
                "as_of": "2026-11-30",
                "county_count": 1,
                "source_url": "https://www.census.gov/",
            }
        ),
        encoding="utf-8",
    )
    (state / "counties.json").write_text(
        json.dumps([{"geoid": "18001", "county_fips": "001", "name": "Adams County"}]),
        encoding="utf-8",
    )
    (state / "sources.json").write_text(
        json.dumps(
            [{"name": "IndianaMap", "url": "https://www.indianamap.org/", "purpose": "GIS"}]
        ),
        encoding="utf-8",
    )


def test_load_state_package_validates_geography_and_provenance(tmp_path: Path):
    write_package(tmp_path)

    package = load_state_package(tmp_path, "IN")

    assert package["state"]["name"] == "Indiana"
    assert package["counties"][0]["geoid"] == "18001"
    assert package["sources"][0]["name"] == "IndianaMap"


def test_load_state_package_rejects_path_traversal(tmp_path: Path):
    with pytest.raises(ValueError, match="two-letter"):
        load_state_package(tmp_path, "../IN")


def test_load_state_package_rejects_duplicate_county_geoids(tmp_path: Path):
    write_package(tmp_path)
    county_file = tmp_path / "IN" / "counties.json"
    county_file.write_text(
        json.dumps(
            [
                {"geoid": "18001", "county_fips": "001", "name": "Adams County"},
                {"geoid": "18001", "county_fips": "001", "name": "Duplicate County"},
            ]
        ),
        encoding="utf-8",
    )
    state_file = tmp_path / "IN" / "state.json"
    state = json.loads(state_file.read_text(encoding="utf-8"))
    state["county_count"] = 2
    state_file.write_text(json.dumps(state), encoding="utf-8")

    with pytest.raises(ValueError, match="unique"):
        load_state_package(tmp_path, "IN")


def test_load_state_package_rejects_county_outside_state_fips(tmp_path: Path):
    write_package(tmp_path)
    county_file = tmp_path / "IN" / "counties.json"
    county_file.write_text(
        json.dumps([{"geoid": "17001", "county_fips": "001", "name": "Adams County"}]),
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="does not match"):
        load_state_package(tmp_path, "IN")


def test_load_state_package_rejects_missing_source_url(tmp_path: Path):
    write_package(tmp_path)
    source_file = tmp_path / "IN" / "sources.json"
    source_file.write_text(
        json.dumps([{"name": "IndianaMap", "url": "javascript:alert(1)"}]),
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="HTTP"):
        load_state_package(tmp_path, "IN")
