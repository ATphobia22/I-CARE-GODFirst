# Kentucky state data package

**State:** Kentucky (KY; FIPS 21)  
**County count:** 120  
**Boundary vintage:** Census TIGERweb Current/BAS27, data as of 2026-11-30  
**Primary dataset:** [U.S. Census Bureau — Kentucky Counties](https://tigerweb.geo.census.gov/tigerwebmain/Files/bas27/tigerweb_bas27_county_ky.html)  
**County-seat reference:** [Kentucky Transportation Cabinet — Counties with County Seats](https://transportation.ky.gov/Planning/Documents/Counties_Numbers_Co_seats.pdf)

## Package contents

- `state.json`: state identity, FIPS, Census vintage, and evidence limitations.
- `counties.json`: all 120 Census county names and five-digit GEOIDs, including the two-digit state FIPS and three-digit county FIPS.
- `sources.json`: official state/federal source catalog, source purpose, and access/refresh notes.

## Source integration boundaries

- KyGovMaps and KyGeoNet provide public geospatial discovery and map services. Service metadata, coordinate reference systems, and dataset dates must be inspected before operational use.
- Kentucky 211 is a United Way referral service, not a government agency. This package catalogs its public directory and makes no claim of a bulk export or API connection.
- The Kentucky Public Health Data Resource Guide describes health facilities/services and other data systems, but explicitly notes that some datasets are confidential and may only have public summaries.
- The Access and Functional Needs GIS maps include location data such as hospitals, health-care facilities, and emergency-manager contacts, along with aggregated planning indicators. These maps are source references; this package does not ingest or certify individual provider records.
- KYEM's area-office directory is a government coordination/contact reference, not a live incident API.
- KyFromAbove publishes imagery and elevation data as acquired; each tile/service has its own vintage.
- Some Kentucky Public Service Commission GIS datasets require an Open Records Request; no restricted access is implemented.
- County formation acts are historical sources, not current boundary authority.

## Evidence boundaries

County names and GEOIDs are administrative reference data, not a directory of facilities. This package does not assert that a county has or lacks any service, provider, shelter, clinic, food pantry, or emergency resource. Facility records must be independently sourced, dated, and reviewed before being marked verified.

## Automated refresh

The shared daily GitHub Actions workflow runs `python scripts/refresh_state_packages.py --write` against every published state package. It fetches the official Census TIGERweb county page over HTTPS, validates the 120-county count and all GEOID/FIPS relationships, and commits only when the official source changes. A failed source check, invalid count, duplicate GEOID, non-Census host, or regressed source date fails the workflow.

For controlled local verification, run `python scripts/refresh_state_packages.py --root data/states` (check only) or add `--write` to write validated changes. Preserve prior source vintages in Git history.
