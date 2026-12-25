# i-CARE GodFirst USA — State data packages

The national API and portal cover all 50 U.S. states through live U.S. Census Bureau TIGERweb geography. Curated state packages add a dated county snapshot and a state-specific official-source catalog.

## Published packages

| State | Postal code | State FIPS | Counties | Census vintage | Source catalog |
|---|---:|---:|---:|---|---:|
| Indiana | IN | 18 | 92 | Current/BAS27, 2026-11-30 | 11 |
| Illinois | IL | 17 | 102 | Current/BAS27, 2026-11-30 | 13 |
| Kentucky | KY | 21 | 120 | Current/BAS27, 2026-11-30 | 14 |
| Ohio | OH | 39 | 88 | Current/BAS27, 2026-11-30 | 11 |
| Michigan | MI | 26 | 83 | Current/BAS27, 2026-11-30 | 13 |
| Wisconsin | WI | 55 | 72 | Current/BAS27, 2026-11-30 | 13 |
| Minnesota | MN | 27 | 87 | Current/BAS27, 2026-11-30 | 12 |
| Iowa | IA | 19 | 99 | Current/BAS27, 2026-11-30 | 13 |

The 42 remaining states are not yet published as curated state packages. The eight published packages contain 743 county records and 100 source-catalog entries in total. Their live Census state and county geography remains available through the national API.

## Branch and merge policy

- Shared platform code, national API routes, refresh workers, portal behavior, and global configuration are changed directly on `main`.
- A state-specific package is prepared only on its corresponding `state/<postal-code-lowercase>` branch.
- Each state branch contains that state's source-backed data, official source catalog, provenance notes, and regression tests.
- State packages merge to `main` only after lint, type checks, seed validation, tests, JavaScript syntax checks, secret scanning, and Docker build pass.
- Do not put shared platform changes in state branches unless they are truly state-specific.

## Required package files

- `state.json`: postal code, state FIPS, state name, Census vintage, source date, county count, and official Census source URL.
- `counties.json`: official county names and five-digit Census GEOIDs. Keep GEOIDs as strings to preserve leading zeros.
- `sources.json`: official state/federal source URLs, purpose, access restrictions, and refresh notes.
- `README.md`: source provenance, update procedure, and evidence boundaries.
- `tests/test_<state>_package.py`: expected county count, GEOID uniqueness/state-prefix checks, source-catalog checks, and API package response.

## Automated updates

The daily `.github/workflows/usa-source-refresh.yml` workflow:
1. Runs lint, type checking, seed validation, and the Python test suite.
2. Fetches each published state's official Census TIGERweb county page over HTTPS.
3. Validates the source date/vintage, county count, unique GEOIDs, state FIPS, and county FIPS.
4. Commits only changed validated county snapshots to `main`.
5. Checks the live Census API for 50 states (excluding DC) and 92 Indiana counties, and checks the live Grants.gov `search2` API.

The portal prefers live Census county results and falls back to a published snapshot only if the live service is unavailable.

## Evidence rules

County names and GEOIDs are administrative geography only. They do not establish facility presence, operating status, service availability, grant eligibility, or a service gap. Source catalogs are discovery aids. Individual facilities and provider records require their own dated primary evidence and review before they can be marked verified. Restricted or paid data sources must not be scraped, bypassed, or represented as connected.
