# Illinois state data package

**State:** Illinois (IL; FIPS 17)  
**County count:** 102  
**Boundary vintage:** Census TIGERweb Current/BAS27, data as of 2026-11-30  
**Primary dataset:** [U.S. Census Bureau — Illinois Counties](https://tigerweb.geo.census.gov/tigerwebmain/Files/bas27/tigerweb_bas27_county_il.html)  
**County-seat reference:** [Illinois Secretary of State — 2025–2026 Blue Book County Map](https://www.ilsos.gov/content/dam/publications/illinois-bluebook/2025-26/map-of-illinois-counties.pdf)

## Package contents

- `state.json`: state identity, FIPS, source vintage, and evidence limitations.
- `counties.json`: all 102 Census county names and five-digit GEOIDs, including the two-digit state FIPS and three-digit county FIPS.
- `sources.json`: federal and state source catalog with purpose, access limits, and refresh notes.

## Source integration boundaries

- Illinois Open Data Portal, the Illinois Geospatial Data Clearinghouse, IDOT GIS, the Illinois Transparency & Accountability Portal, IDPH public maps, IEMA-OHS, and the Secretary of State Blue Book are catalogued as official sources.
- 211 Illinois provides a public directory and referral service. Its directory-management page states that API access is provided through an annual paid subscription; this package does not claim an API connection, bulk data license, or copied provider records.
- IDPH IQuery provides county-level data, but the dashboard requires an Illinois.gov account and local-health-department access. No restricted login or data extraction is implemented.
- Public-health indicators are aggregated planning data. They are not facility inventories and do not establish that a provider is open or accepting clients.
- IEMA-OHS's Emergency Operations Plan is a planning and coordination document, not a live incident feed.
- County seats are documented by the Blue Book source; they are not inserted into the Census county snapshot because the Census refresh worker owns that file.

## Evidence boundaries

County names and GEOIDs are administrative reference data, not a directory of facilities. This package does not assert that a county has or lacks any service, provider, shelter, clinic, food pantry, or emergency resource. Facility records must be independently sourced, dated, and reviewed before being marked verified.

## Automated refresh

The shared daily GitHub Actions workflow runs `python scripts/refresh_state_packages.py --write` against every published state package. The worker fetches the official Census TIGERweb county page over HTTPS, validates the 102-county count and all GEOID/FIPS relationships, and commits only when the official source changes. A failed source check, invalid count, duplicate GEOID, non-Census host, or regressed source date fails the workflow.

For controlled local verification, run `python scripts/refresh_state_packages.py --root data/states` (check only) or add `--write` to write validated changes. Preserve prior source vintages in Git history.
