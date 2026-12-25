# Michigan state data package

**State:** Michigan (MI; FIPS 26)  
**County count:** 83  
**Boundary vintage:** Census TIGERweb Current/BAS27, data as of 2026-11-30  
**Primary dataset:** [U.S. Census Bureau — Michigan Counties](https://tigerweb.geo.census.gov/tigerwebmain/Files/bas27/tigerweb_bas27_county_mi.html)

## Package contents

- `state.json`: state identity, FIPS, Census vintage, source date, county count, and official Census source URL.
- `counties.json`: all 83 Census county names and five-digit GEOIDs.
- `sources.json`: official federal/state source catalog with access boundaries and refresh notes.

## Source integration boundaries

- Michigan's statewide Open Data Portal announced a service-provider transition in December 2026. Existing dataset URLs and API connections may need to be updated; re-check the catalog and dataset metadata before integration.
- The separate State of Michigan GIS Open Data Portal provides public downloads and API options. Its Michigan Geographic Framework (MGF) county boundaries are maintained by DTMB's Center for Shared Solutions; MCD and city layers have their own update cycles.
- Michigan 211 is a statewide referral network coordinated through regional contact centers. This package catalogs its public search and referral service but does not claim a bulk data license or provider API connection.
- Michigan Community Health Information contains county and local-health-department health statistics. Aggregated health indicators are not a facility inventory.
- Licensed-facility datasets are available in the Michigan GIS Open Data Portal, but are not yet ingested or independently verified as current operating locations.
- MSP/EMHSD county emergency-management coordinator directories and coverage maps are contact references, not live incident feeds.
- RAPT and the Michigan Risk Index are planning tools; risk indicators are not real-time incident alerts.
- EGLE environmental GIS layers are environmental/geologic data and do not establish community service availability.

## Evidence boundaries

County names and GEOIDs are administrative reference data, not a directory of facilities. This package does not assert that a county has or lacks any service, provider, shelter, clinic, food pantry, or emergency resource. Facility records must be independently sourced, dated, and reviewed before being marked verified.

## Automated refresh

The shared daily GitHub Actions workflow fetches this state's official Census TIGERweb county page over HTTPS, validates the 83-county count and all GEOID/FIPS relationships, and commits only when the official source changes. A failed source check, invalid count, duplicate GEOID, non-Census host, or regressed source date fails the workflow.

For controlled local verification, run `python scripts/refresh_state_packages.py --root data/states` (check only) or add `--write` to write validated changes. Preserve prior source vintages in Git history.
