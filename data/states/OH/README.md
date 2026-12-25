# Ohio state data package

**State:** Ohio (OH; FIPS 39)  
**County count:** 88  
**Boundary vintage:** Census TIGERweb Current/BAS27, data as of 2026-11-30  
**Primary dataset:** [U.S. Census Bureau — Ohio Counties](https://tigerweb.geo.census.gov/tigerwebmain/Files/bas27/tigerweb_bas27_county_oh.html)

## Package contents

- `state.json`: state identity, FIPS, Census vintage, source date, county count, and source URL.
- `counties.json`: all 88 official Census county names and five-digit GEOIDs.
- `sources.json`: state/federal source catalog with purpose, refresh notes, and access boundaries.

## Source integration boundaries

- OGRIP and GEOhio provide public GIS data and REST service discovery. Each service must be inspected for metadata, owner, coordinate reference system, and update date before integration.
- Ohio Department of Health's local health department directory is a government-maintained directory; records still require direct confirmation before being marked verified.
- Ohio DataOhio OneSource contains healthcare and public-health organization data and is listed with daily refresh frequency, but its DataOhio record requires login and access approval. This package does not bypass access controls or claim that OneSource is connected.
- Ohio 211 is a statewide 24/7 referral system serving all 88 counties. Its public dashboard is aggregated to protect caller privacy; this package does not claim access to caller records or a provider API.
- Ohio EMA pages are emergency-preparedness and county-contact references, not a live incident feed.
- State-owned real-property data is a property inventory, not evidence of public service access.
- Ohio NG9-1-1 guidance states that county GIS data is locally controlled; county agencies remain responsible for the accuracy and completeness of their local data.

## Evidence boundaries

County names and GEOIDs are administrative reference data, not a directory of facilities. This package does not assert that a county has or lacks any service, provider, shelter, clinic, food pantry, or emergency resource. Facility records must be independently sourced, dated, and reviewed before being marked verified.

## Automated refresh

The shared daily GitHub Actions workflow fetches this state's official Census TIGERweb county page over HTTPS, validates the 88-county count and all GEOID/FIPS relationships, and commits only when the official source changes. A failed source check, invalid count, duplicate GEOID, non-Census host, or regressed source date fails the workflow.

For controlled local verification, run `python scripts/refresh_state_packages.py --root data/states` (check only) or add `--write` to write validated changes. Preserve prior source vintages in Git history.
