"""Refresh checked-in state county snapshots from official Census TIGERweb pages."""
from __future__ import annotations

import argparse
import json
import re
from datetime import date, datetime
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlparse
from urllib.request import Request, urlopen

DEFAULT_ROOT = Path(__file__).resolve().parents[1] / "data" / "states"
USER_AGENT = "i-CARE-GODFirst-state-data-refresh/1.0"
STATE_FIPS_PATTERN = re.compile(r"^\d{2}$")
COUNTY_FIPS_PATTERN = re.compile(r"^\d{3}$")
GEOID_PATTERN = re.compile(r"^\d{5}$")
AS_OF_PATTERN = re.compile(r"Data as of ([A-Za-z]+ \d{1,2}, \d{4})", re.IGNORECASE)
VINTAGE_PATTERN = re.compile(r"Current/([A-Za-z0-9]+)", re.IGNORECASE)


class _TableParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.rows: list[list[str]] = []
        self.title_parts: list[str] = []
        self._row: list[str] | None = None
        self._cell: list[str] | None = None
        self._in_title = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "title":
            self._in_title = True
        elif tag == "tr":
            self._row = []
        elif tag in {"td", "th"} and self._row is not None:
            self._cell = []

    def handle_data(self, data: str) -> None:
        if self._cell is not None:
            self._cell.append(data)
        if self._in_title:
            self.title_parts.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag in {"td", "th"} and self._cell is not None and self._row is not None:
            self._row.append(" ".join("".join(self._cell).split()))
            self._cell = None
        elif tag == "tr" and self._row is not None:
            if self._row:
                self.rows.append(self._row)
            self._row = None
            self._cell = None
        elif tag == "title":
            self._in_title = False


def parse_census_counties(
    html: str,
    state_fips: str,
    expected_count: int,
) -> tuple[list[dict[str, str]], str, str]:
    """Parse the official TIGERweb county table with strict state/count checks."""
    if not isinstance(state_fips, str) or not STATE_FIPS_PATTERN.fullmatch(state_fips):
        raise ValueError("state_fips must be a two-digit FIPS code")
    if expected_count < 1:
        raise ValueError("expected_count must be positive")

    parser = _TableParser()
    parser.feed(html)
    title = " ".join(parser.title_parts)
    as_of_match = AS_OF_PATTERN.search(title)
    vintage_match = VINTAGE_PATTERN.search(title)
    if as_of_match is None or vintage_match is None:
        raise ValueError("Census source title is missing its data date or vintage")
    as_of = datetime.strptime(as_of_match.group(1), "%B %d, %Y").date().isoformat()
    vintage = vintage_match.group(1).upper()

    header_index = next(
        (
            index
            for index, row in enumerate(parser.rows)
            if {"GEOID", "STATE", "COUNTY", "NAME"}.issubset({cell.upper() for cell in row})
        ),
        None,
    )
    if header_index is None:
        raise ValueError("Census county table is missing required GEOID/FIPS columns")

    header = [cell.upper() for cell in parser.rows[header_index]]
    columns = {name: header.index(name) for name in ("GEOID", "STATE", "COUNTY", "NAME")}
    items: list[dict[str, str]] = []
    for row in parser.rows[header_index + 1 :]:
        if len(row) <= max(columns.values()):
            continue
        if row[columns["STATE"]] != state_fips:
            continue
        geoid = row[columns["GEOID"]]
        county_fips = row[columns["COUNTY"]]
        name = row[columns["NAME"]]
        if not GEOID_PATTERN.fullmatch(geoid):
            raise ValueError(f"invalid county GEOID from Census source: {geoid!r}")
        if not COUNTY_FIPS_PATTERN.fullmatch(county_fips):
            raise ValueError(f"invalid county FIPS from Census source: {county_fips!r}")
        if geoid != state_fips + county_fips:
            raise ValueError(f"county GEOID {geoid} does not match state/county FIPS")
        if not name:
            raise ValueError(f"county {geoid} is missing its official name")
        items.append(
            {
                "geoid": geoid,
                "state_fips": state_fips,
                "county_fips": county_fips,
                "name": name,
            }
        )

    items.sort(key=lambda item: item["geoid"])
    geoids = [item["geoid"] for item in items]
    if len(items) != expected_count:
        raise ValueError(
            f"Census returned {len(items)} county records; expected {expected_count}"
        )
    if len(set(geoids)) != len(geoids):
        raise ValueError("Census county GEOIDs are not unique")
    return items, as_of, vintage


def _fetch_source(url: str) -> str:
    parsed = urlparse(url)
    if parsed.scheme != "https" or parsed.hostname != "tigerweb.geo.census.gov":
        raise ValueError("state county source must use the official Census TIGERweb HTTPS host")
    request = Request(url, headers={"User-Agent": USER_AGENT, "Accept": "text/html"})
    with urlopen(request, timeout=45) as response:
        if response.status != 200:
            raise RuntimeError(f"Census source returned HTTP {response.status}")
        return response.read().decode("utf-8", errors="strict")


def refresh_state_packages(root: Path, write: bool = False) -> int:
    """Refresh every installed state package; return number of changed packages."""
    changed = 0
    state_files = sorted(root.glob("*/state.json"))
    if not state_files:
        print(json.dumps({"status": "no_published_state_packages", "root": str(root)}))
        return 0

    for state_file in state_files:
        state = json.loads(state_file.read_text(encoding="utf-8"))
        state_code = state.get("state_code")
        state_fips = state.get("state_fips")
        expected_count = state.get("county_count")
        source_url = state.get("source_url")
        if not isinstance(state_code, str) or state_file.parent.name != state_code:
            raise ValueError(f"state package directory does not match metadata: {state_file}")
        if not isinstance(state_fips, str) or not STATE_FIPS_PATTERN.fullmatch(state_fips):
            raise ValueError(f"invalid state FIPS in {state_file}")
        if not isinstance(expected_count, int) or expected_count < 1:
            raise ValueError(f"invalid county_count in {state_file}")
        if not isinstance(source_url, str):
            raise ValueError(f"missing Census source_url in {state_file}")

        html = _fetch_source(source_url)
        counties, source_as_of, vintage = parse_census_counties(
            html, state_fips, expected_count
        )
        current_as_of = date.fromisoformat(state["as_of"])
        fetched_as_of = date.fromisoformat(source_as_of)
        if fetched_as_of < current_as_of:
            raise ValueError(
                f"Census source vintage regressed for {state_code}: "
                f"{source_as_of} < {state['as_of']}"
            )

        county_file = state_file.parent / "counties.json"
        current_counties = json.loads(county_file.read_text(encoding="utf-8"))
        next_state = dict(state)
        next_state["as_of"] = source_as_of
        next_state["vintage"] = vintage
        state_changed = next_state != state
        counties_changed = counties != current_counties
        if state_changed or counties_changed:
            changed += 1
            print(
                json.dumps(
                    {
                        "state": state_code,
                        "source_as_of": source_as_of,
                        "vintage": vintage,
                        "county_count": len(counties),
                        "state_metadata_changed": state_changed,
                        "county_data_changed": counties_changed,
                        "write": write,
                    }
                )
            )
            if write:
                state_file.write_text(
                    json.dumps(next_state, ensure_ascii=False, indent=2) + "\n",
                    encoding="utf-8",
                )
                county_file.write_text(
                    json.dumps(counties, ensure_ascii=False, indent=2) + "\n",
                    encoding="utf-8",
                )
        else:
            print(
                json.dumps(
                    {
                        "state": state_code,
                        "source_as_of": source_as_of,
                        "vintage": vintage,
                        "county_count": len(counties),
                        "status": "current",
                    }
                )
            )
    return changed


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--write",
        action="store_true",
        help="write newer official county data into checked-in state packages",
    )
    parser.add_argument(
        "--root",
        type=Path,
        default=DEFAULT_ROOT,
        help="state package root (used by tests and controlled maintenance)",
    )
    args = parser.parse_args()
    changed = refresh_state_packages(args.root, write=args.write)
    print(json.dumps({"changed_packages": changed, "write": args.write}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
