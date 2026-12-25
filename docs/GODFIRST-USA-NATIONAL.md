# i-CARE GodFirst USA national extension

This branch extends the existing Tri-State iCARE application without replacing
its Pages landing page or existing local datasets. It adds live, on-demand
adapters for official national geography and federal grant discovery.

## Public portal

The FastAPI-served public reference portal is available at `/usa.html` when the backend is deployed. It loads state/county geography, published state packages, the national source registry, and Grants.gov search from same-origin API routes. It uses safe text rendering for upstream content and does not claim facility verification or government affiliation. GitHub Pages alone cannot execute this backend; the API and portal must be hosted together or the frontend must be configured for an approved API origin.

- `GET /api/usa/research/ledger`: public, version-controlled research ledger with 50-state progress, canonical source IDs, discovered business locations, dated funding opportunities, and audit events. This is the restart/deduplication source of truth; it does not certify provider verification or grant eligibility.
## New endpoints

- `GET /api/usa/sources`: source registry and evidence policy.
- `GET /api/usa/states`: live Census TIGERweb state features (exactly 50 states; DC and territories are excluded).
- `GET /api/usa/counties?state_fips=18`: live county features for a two-digit state FIPS.
- `GET /api/usa/state/IN/package`: validated, vintage-labelled Indiana state package (92 county GEOIDs plus official source catalog); returns 404 until a state package is published.
- `GET /api/usa/funding/search?keyword=rural%20health`: live public Grants.gov opportunity search.
- `POST /api/usa/cache/refresh`: invalidate national public-data cache; requires configured `ADMIN_TOKEN`.

## Evidence and verification policy

- Census TIGERweb supplies official geography features and GEOIDs; it does not certify community facilities.
- Grants.gov search results are opportunity leads. The official full opportunity package controls eligibility, applicant types, match, allowable costs, amendments, and closing date.
- Existing Tri-State beacons and directory rows are not copied across states or re-labelled as national data.
- An absent beacon record is not a service gap. A gap requires an independently reviewed, approved assessment with documented scope, date, service taxonomy, search radius, and source completeness.
- No application submission, award, government affiliation, or eligibility determination is claimed.

## Auto-update model

The GitHub Actions workflow runs daily and on demand. It validates the codebase, refreshes each published state package from its official Census TIGERweb county page, validates state/county FIPS and record counts, and commits only changed county snapshots to `main`. It also makes a live Census query for all 92 Indiana counties and a live Grants.gov `search2` request as upstream health checks. The refresh worker rejects non-Census hosts, malformed GEOIDs, duplicate counties, unexpected counts, and regressed source dates. The portal prefers live Census county results and falls back to the checked-in snapshot only if the live service is unavailable. Indiana, Illinois, Kentucky, Ohio, Michigan, and Wisconsin, and Minnesota, and Iowa are the first eight published state packages; the remaining 42 states are added one state branch at a time. Facility and service coverage data are not inferred from county geography.

## Production deployment

The existing Docker Compose profile is local SQLite, not a production PostGIS stack. Production requires a managed PostgreSQL/PostGIS service, a private database network, TLS ingress, persistent secrets, and a deployment target. Do not publish `ADMIN_TOKEN`, database passwords, Census/Grants credentials, or provider tokens in GitHub files. Grants.gov public `search2` does not require an API key.

Before public launch, add a migration-backed national jurisdiction table and facility verification workflow with named reviewers, immutable audit history, source citations, geospatial point validation, and an explicit state-by-state onboarding checklist. The current endpoints provide live authoritative geography and opportunity discovery but do not yet persist all counties or claim nationwide beacon coverage.

## Official references

- Census TIGERweb: https://www.census.gov/data/developers/data-sets/TIGERweb-map-service.html
- Census TIGERweb live service: https://tigerweb.geo.census.gov/
- Grants.gov API guide: https://www.grants.gov/api/api-guide
- Grants.gov search2: https://www.grants.gov/api/common/search2
- Grants.gov fetchOpportunity: https://www.grants.gov/api/common/fetchopportunity
- FEMA OpenFEMA: https://www.fema.gov/about/openfema
- USDA Community Facilities: https://www.rd.usda.gov/programs-services/community-facilities
- EPA WIFIA: https://www.epa.gov/wifia
