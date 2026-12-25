# Minnesota state data package

**State:** Minnesota (MN; FIPS 27)  
**County count:** 87  
**Boundary vintage:** Census TIGERweb Current/BAS27, data as of 2026-11-30  
**Primary dataset:** [U.S. Census Bureau — Minnesota Counties](https://tigerweb.geo.census.gov/tigerwebmain/Files/bas27/tigerweb_bas27_county_mn.html)

## Package contents

- `state.json`: state identity, FIPS, Census vintage, source date, county count, and official source URL.
- `counties.json`: all 87 Census county names and five-digit GEOIDs.
- `sources.json`: state/federal source catalog with purpose, data coverage, and privacy/access boundaries.

## Source integration boundaries

- Minnesota Geospatial Commons includes state, regional, county, city, and other publishers. Each layer must be checked for its source owner, publication date, coordinate system, and spatial coverage.
- The MDH Public Health Data Access Portal provides summary-level health/environmental data. Some small-population county results are suppressed or aggregated to protect privacy.
- The County-Level Health Indicators spreadsheet is a curated index of measures, not an exhaustive or single-vintage dataset.
- Minnesota 211 is a United Way referral service, not a government agency. It is free, confidential, and available 24/7/365; no caller records or provider API integration are included.
- Local public health agency and community health board jurisdictions do not necessarily match county boundaries; do not assume a one-to-one county join.
- HSEM regional program coordinator maps are dated contact references, not live incident feeds.
- Emergency Service Zones are compiled only from counties that opted in to share data. The 2026-12-15 dataset contained 60 counties, not all 87.
- MnDOT, DNR, and MPCA layers have independent data vintages and quality rules; they are catalogued but not yet ingested into i-CARE.

## Evidence boundaries

County names and GEOIDs are administrative reference data, not a directory of facilities. This package does not assert that a county has or lacks any service, provider, shelter, clinic, food pantry, or emergency resource. Facility records must be independently sourced, dated, and reviewed before being marked verified.

## Automated refresh

The shared daily GitHub Actions workflow fetches this state's official Census TIGERweb county page over HTTPS, validates the 87-county count and all GEOID/FIPS relationships, and commits only when the official source changes. A failed source check, invalid count, duplicate GEOID, non-Census host, or regressed source date fails the workflow.

For controlled local verification, run `python scripts/refresh_state_packages.py --root data/states` (check only) or add `--write` to write validated changes. Preserve prior source vintages in Git history.
