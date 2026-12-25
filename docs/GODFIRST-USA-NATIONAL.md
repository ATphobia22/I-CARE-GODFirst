# i-CARE GodFirst USA national extension

This branch extends the existing Tri-State iCARE application without replacing
its Pages landing page or existing local datasets. It adds live, on-demand
adapters for official national geography and federal grant discovery.

## New endpoints

- `GET /api/usa/sources`: source registry and evidence policy.
- `GET /api/usa/states`: live Census TIGERweb state features (exactly 50 states; DC and territories are excluded).
- `GET /api/usa/counties?state_fips=18`: live county features for a two-digit state FIPS.
- `GET /api/usa/funding/search?keyword=rural%20health`: live public Grants.gov opportunity search.
- `POST /api/usa/cache/refresh`: invalidate national public-data cache; requires configured `ADMIN_TOKEN`.

## Evidence and verification policy

- Census TIGERweb supplies official geography features and GEOIDs; it does not certify community facilities.
- Grants.gov search results are opportunity leads. The official full opportunity package controls eligibility, applicant types, match, allowable costs, amendments, and closing date.
- Existing Tri-State beacons and directory rows are not copied across states or re-labelled as national data.
- An absent beacon record is not a service gap. A gap requires an independently reviewed, approved assessment with documented scope, date, service taxonomy, search radius, and source completeness.
- No application submission, award, government affiliation, or eligibility determination is claimed.

## Auto-update model

The GitHub Actions workflow runs daily and on demand. It validates the codebase and checks availability of the Census TIGERweb service and Grants.gov developer documentation. User-facing geography and opportunity data are fetched live and cached briefly by the API. This is deliberately not a static snapshot that can silently become stale.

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
