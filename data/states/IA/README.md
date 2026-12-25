# Iowa state data package

**State:** Iowa (IA; FIPS 19)  
**County count:** 99  
**Boundary vintage:** Census TIGERweb Current/BAS27, data as of 2026-11-30  
**Primary dataset:** [U.S. Census Bureau — Iowa Counties](https://tigerweb.geo.census.gov/tigerwebmain/Files/bas27/tigerweb_bas27_county_ia.html)

## Package contents

- `state.json`: state identity, FIPS, Census vintage, source date, county count, and official Census source URL.
- `counties.json`: all 99 Census county names and five-digit GEOIDs.
- `sources.json`: official/statewide source catalog with access, freshness, and coverage notes.

## Source integration boundaries

- The Iowa Data Hub moved to a Google-hosted platform on June 4, 2026. Older dataset/report URLs changed; validate the current asset catalog and API identifiers before integration.
- Iowa GeoData is the statewide geospatial clearinghouse. Iowa Geographic Map Server, DNR services, and DOT layers have their own owners, coordinate systems, and data vintages.
- The Iowa HHS Public Health Tracking Portal publishes population-level health/environment data. Each topic has its own geography, year, suppression, and methodology rules.
- Iowa HSEMD's county coordinator list was dated 2026-10-29 and is a contact directory, not a live incident feed.
- Iowa 211 describes statewide 24/7 support; an older 2024 information sheet stated availability in 95 counties. Do not assume every service is available in every county; confirm service-area eligibility with 211.
- Iowa 511's county-road-closure layer was reported to have data from 79 counties on the cited state disaster-resources page. This layer is partial and must not be interpreted as all-99-county coverage.
- The IowaGISData.org county GIS repository is intended for county/agency sharing and may require authorization; no restricted data is included.

## Evidence boundaries

County names and GEOIDs are administrative reference data, not a directory of facilities. This package does not assert that a county has or lacks any service, provider, shelter, clinic, food pantry, or emergency resource. Facility records must be independently sourced, dated, and reviewed before being marked verified.

## Automated refresh

The shared daily GitHub Actions workflow fetches this state's official Census TIGERweb county page over HTTPS, validates the 99-county count and all GEOID/FIPS relationships, and commits only when the official source changes. A failed source check, invalid count, duplicate GEOID, non-Census host, or regressed source date fails the workflow.

For controlled local verification, run `python scripts/refresh_state_packages.py --root data/states` (check only) or add `--write` to write validated changes. Preserve prior source vintages in Git history.
