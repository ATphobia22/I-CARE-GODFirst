"""Static contract checks for the i-CARE USA public reference portal."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_usa_portal_page_and_script_are_shipped():
    page = (ROOT / "frontend" / "usa.html").read_text(encoding="utf-8")
    script = (ROOT / "frontend" / "js" / "usa.js").read_text(encoding="utf-8")

    assert 'src="js/usa.js"' in page
    assert "/api/usa/states" in script
    assert "/api/usa/counties" in script
    assert "/api/usa/funding/search" in script
    assert "/api/usa/sources" in script


def test_usa_portal_explains_evidence_boundaries():
    page = (ROOT / "frontend" / "usa.html").read_text(encoding="utf-8")

    assert "not a government agency" in page
    assert "not proof of facility presence" in page
    assert "not a service-gap determination" in page

def test_usa_portal_renders_untrusted_api_data_as_text():
    script = (ROOT / "frontend" / "js" / "usa.js").read_text(encoding="utf-8")

    assert "textContent" in script
    assert "innerHTML" not in script
    assert 'rel = "noopener noreferrer"' in script
