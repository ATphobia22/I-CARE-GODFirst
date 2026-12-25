# i-CARE GodFirst USA — State data packages

The national API and portal cover all 50 U.S. states through live U.S. Census Bureau TIGERweb geography. Curated state packages add a dated county snapshot and a state-specific official-source catalog.

## Publication status (2026-12-25)

**Fully published on main (complete 4-file packages):**  
DE, HI, IA, IL, IN, KY, MI, MN, OH, RI, WI  
(plus partial scaffolding for AK, NH, VT — counties/sources completing in follow-on commits)

**Complete local packages ready for remaining states:**  
All 50 states have validated packages (state.json + counties.json from live Census BAS27 + sources.json with 211/USDA/Grants.gov/988 + README).  
Local artifact root: project `artifacts/iCARE-state-registry/packages/{CODE}/`

| State | Postal | Status |
|-------|--------|--------|
| Alabama | AL | Ready (local complete) |
| Alaska | AK | Publishing |
| Arizona | AZ | Ready |
| Arkansas | AR | Ready |
| California | CA | Ready |
| Colorado | CO | Ready |
| Connecticut | CT | Ready |
| Delaware | DE | **Published** |
| Florida | FL | Ready |
| Georgia | GA | Ready |
| Hawaii | HI | **Published** |
| Idaho | ID | Ready |
| Illinois | IL | **Published** |
| Indiana | IN | **Published** |
| Iowa | IA | **Published** |
| Kansas | KS | Ready |
| Kentucky | KY | **Published** |
| Louisiana | LA | Ready |
| Maine | ME | Ready |
| Maryland | MD | Ready |
| Massachusetts | MA | Ready |
| Michigan | MI | **Published** |
| Minnesota | MN | **Published** |
| Mississippi | MS | Ready |
| Missouri | MO | Ready |
| Montana | MT | Ready |
| Nebraska | NE | Ready |
| Nevada | NV | Ready |
| New Hampshire | NH | Publishing |
| New Jersey | NJ | Ready |
| New Mexico | NM | Ready |
| New York | NY | Ready |
| North Carolina | NC | Ready |
| North Dakota | ND | Ready |
| Ohio | OH | **Published** |
| Oklahoma | OK | Ready |
| Oregon | OR | Ready |
| Pennsylvania | PA | Ready |
| Rhode Island | RI | **Published** |
| South Carolina | SC | Ready |
| South Dakota | SD | Ready |
| Tennessee | TN | Ready |
| Texas | TX | Ready |
| Utah | UT | Ready |
| Vermont | VT | Publishing |
| Virginia | VA | Ready |
| Washington | WA | Ready |
| West Virginia | WV | Ready |
| Wisconsin | WI | **Published** |
| Wyoming | WY | Ready |

## Required package files

- `state.json` — postal code, state FIPS, name, Census vintage, county count, official Census URL
- `counties.json` — official county names and five-digit Census GEOIDs (strings)
- `sources.json` — official state/federal source URLs, purpose, refresh notes
- `README.md` — provenance, evidence boundaries, lighthouse emphasis

## Loader and API

- `backend/app/services/state_packages.py` — `load_state_package()` validates GEOIDs and sources
- `GET /api/usa/state/{state_code}/package` — serves published packages
- Live Census remains available via `/api/usa/states` and `/api/usa/counties`

## Evidence rules

County names and GEOIDs are administrative geography only. They do not establish facility presence, operating status, service availability, grant eligibility, or a service gap. Source catalogs are discovery aids. Independent verification is required before any facility is marked verified. Essential help is never conditional on belief.

*We love our communities. We love GOD. Every state has a package that points to the light.*
