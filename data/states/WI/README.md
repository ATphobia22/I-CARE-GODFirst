# Wisconsin state data package

**State:** Wisconsin (WI; FIPS 55)  
**County count:** 72  
**Boundary vintage:** Census TIGERweb Current/BAS27, data as of 2026-11-30  
**Primary dataset:** [U.S. Census Bureau — Wisconsin Counties](https://tigerweb.geo.census.gov/tigerwebmain/Files/bas27/tigerweb_bas27_county_wi.html)

## Package contents

- `state.json`: state identity, FIPS, Census vintage, source date, county count, and source URL.
- `counties.json`: all 72 Census county names and five-digit GEOIDs.
- `sources.json`: official federal/state and statewide community-resource source catalog with refresh and access notes.

## Source integration boundaries

- The Wisconsin Department of Administration geographic-code tables are a complementary reference; Census TIGERweb remains the source of truth for this package's county GEOIDs.
- GeoData@Wisconsin and the state agency GIS directory expose many state/local geospatial datasets. Service owners, coordinate systems, access terms, and publication dates must be checked before ingestion.
- The DHS Open Spatial Data Portal provides public download and service endpoints for hospitals, clinics, service areas, local health departments, long-term care, and other layers. It is catalogued but not yet connected to i-CARE.
- Wisconsin has 84 local health departments and 12 tribal health departments. Some local health department jurisdictions cover only a portion of a county, so local health districts must not be treated as a one-to-one county mapping.
- WISH provides county and local-health-department statistical data using protected databases. Only public aggregate query results may be used; respect suppression and privacy rules.
- The Wisconsin Local Community Dataset contains more than 800 social/community indicators; its published edition is dated 2025-11-12. Do not represent it as real-time.
- 211 Wisconsin is a statewide nonprofit referral network with six regional contact centers and 24/7/365 coverage. Its public dashboard is aggregated; no individual client records are available or included here.
- DNR GIS data commonly use Wisconsin Transverse Mercator WTM83 (WKID 3071). Transform coordinates explicitly before combining with WGS84 layers.
- WisDOT makes many GIS layers public, but traffic counts, WISLR, and other datasets may require a direct request and separate terms.
- ReadyWisconsin is an emergency-preparedness and situation-update resource, not a direct live incident API.

## Evidence boundaries

County names and GEOIDs are administrative reference data, not a directory of facilities. This package does not assert that a county has or lacks any service, provider, shelter, clinic, food pantry, or emergency resource. Facility records must be independently sourced, dated, and reviewed before being marked verified.

## Automated refresh

The shared daily GitHub Actions workflow fetches this state's official Census TIGERweb county page over HTTPS, validates the 72-county count and all GEOID/FIPS relationships, and commits only when the official source changes. A failed source check, invalid count, duplicate GEOID, non-Census host, or regressed source date fails the workflow.

For controlled local verification, run `python scripts/refresh_state_packages.py --root data/states` (check only) or add `--write` to write validated changes. Preserve prior source vintages in Git history.
