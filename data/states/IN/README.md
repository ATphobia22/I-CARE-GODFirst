# Indiana state data package

**State:** Indiana (IN; FIPS 18)  
**County count:** 92  
**Boundary vintage:** Census TIGERweb Current/BAS27, data as of 2026-11-30  
**Primary dataset:** [U.S. Census Bureau — Indiana Counties](https://tigerweb.geo.census.gov/tigerwebmain/Files/bas27/tigerweb_bas27_county_in.html)

## Package contents

- `state.json`: state identity, FIPS, source vintage, and evidence limitations.
- `counties.json`: all 92 county names and five-digit Census GEOIDs, including the two-digit state FIPS and three-digit county FIPS.
- `sources.json`: official state and federal source catalogue with purpose and refresh notes.

## Data integrity and evidence boundaries

- County names and GEOIDs are administrative reference data, not a directory of facilities.
- The package does not claim that a county has or lacks any service, provider, shelter, clinic, food pantry, or emergency resource.
- IndianaMap address points and the state geocoder may help resolve addresses; neither proves that an organization is operating at a location.
- Indiana 211 is catalogued as a referral channel. This package does not claim API access or automatically copy its provider records.
- Facility records must be independently sourced, dated, and reviewed before being marked verified.
- Census boundary vintage and provider-level update dates must be preserved when future refreshes replace this snapshot.

## Refresh procedure

The shared daily GitHub Actions workflow runs `python scripts/refresh_state_packages.py --write` against every published state package. The worker fetches the package's official Census TIGERweb county page over HTTPS, parses its published vintage and data date, verifies the 92-county count and all GEOID/FIPS relationships, and writes only when the official source changes. Changed files are committed to `main` by the workflow. A failed source check, invalid record count, duplicate GEOID, non-Census host, or older source date fails the run rather than silently publishing questionable data.

For controlled local verification, run `python scripts/refresh_state_packages.py --root data/states` (check only) or `python scripts/refresh_state_packages.py --root data/states --write` (write validated changes). Preserve the prior source vintage in Git history; do not overwrite provenance with a guessed update date.

## Official source notes

The Indiana Geographic Information Office reports that its current Address Points, State Geocoder, Administrative Boundaries, Road Centerlines, and Parcel Boundaries web services are made available for public access and that its 2025 Data Harvest web services automatically refresh each year. Dataset-specific metadata remains authoritative for each service.
