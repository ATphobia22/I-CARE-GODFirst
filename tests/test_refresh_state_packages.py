"""Tests for automatic Census county-package refresh parsing."""

HTML = """
<html>
<head><title>State of Indiana Counties - Current/BAS27 - Data as of November 30, 2026</title></head>
<body>
<table>
<tr><th>MTFCC</th><th>OID</th><th>GEOID</th><th>STATE</th>
<th>COUNTY</th><th>COUNTYNS</th><th>BASENAME</th><th>NAME</th></tr>
<tr><td>G4020</td><td>1</td><td>18001</td><td>18</td>
<td>001</td><td>123</td><td>Adams</td><td>Adams County</td></tr>
<tr><td>G4020</td><td>2</td><td>18003</td><td>18</td>
<td>003</td><td>124</td><td>Allen</td><td>Allen County</td></tr>
<tr><td>G4020</td><td>3</td><td>17001</td><td>17</td>
<td>001</td><td>125</td><td>Adams</td><td>Adams County</td></tr>
</table>
</body>
</html>
"""


def test_parse_census_counties_filters_state_and_preserves_geoid_strings():
    from scripts.refresh_state_packages import parse_census_counties

    rows, as_of, vintage = parse_census_counties(HTML, "18", expected_count=2)

    assert [row["geoid"] for row in rows] == ["18001", "18003"]
    assert [row["county_fips"] for row in rows] == ["001", "003"]
    assert as_of == "2026-11-30"
    assert vintage == "BAS27"


def test_parse_census_counties_rejects_wrong_record_count():
    import pytest

    from scripts.refresh_state_packages import parse_census_counties

    with pytest.raises(ValueError, match="expected 3"):
        parse_census_counties(HTML, "18", expected_count=3)


def test_parse_census_counties_rejects_invalid_state_fips():
    import pytest

    from scripts.refresh_state_packages import parse_census_counties

    with pytest.raises(ValueError, match="two-digit"):
        parse_census_counties(HTML, "Indiana", expected_count=2)

def test_refresh_worker_is_a_noop_before_any_state_package_is_published(tmp_path):
    from scripts.refresh_state_packages import refresh_state_packages

    assert refresh_state_packages(tmp_path, write=False) == 0
