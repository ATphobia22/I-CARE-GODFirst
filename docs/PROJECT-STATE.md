# iCARE GodFirst USA — durable project save state

> **CORRECTED BASELINE 2026-12-25 (Anthony audit):** Research-ledger rows are NOT published state packages. In this source repo, `data/states/` held 20 state directories each with four files: **11 complete** (DE, HI, IA, IL, IN, KY, MI, MN, OH, RI, WI), **9 partial/stub** (AK, AZ, CT, MA, ME, NH, NV, VT, WY), and **30 states + DC + PR missing**. The "8 state packages" and 50-state-matrix claims below are historical snapshots, not current completion. All 52 jurisdictions now have complete four-file packages in the national platform repo `ATphobia22/i-CARE-GODFirst-USA` (`data/states/<XX>/`, dashboard State Package routing, commits 312ff60/6032fd7/148d6d3), live at https://tri-state-grant-matrix.pages.dev/dashboard. The recorded main SHA below is a historical checkpoint, not current head — verify head from git history before relying on it.

**Updated:** 2026-12-25  
**Repository:** https://github.com/ATphobia22/I-CARE-GODFirst  
**Latest recorded main SHA:** `a409d403c0d3ad26df676bff064ce53128650d97`

## Read first on every restart

1. `docs/ICARE-LIGHTHOUSE-AND-CRISIS-WATCH.md`
2. `data/registry/source-ledger.json`
3. `docs/GODFIRST-USA-NATIONAL.md`
4. `README.md`

## GodFirst positive community impact standard

- Canonical framework: `docs/positive-impact-framework.json` (schema 1.0.0). Read it before changing Lighthouse Test, Love · Grace · Mercy, Crisis Watch, needs-met measurement, map layers, or positive-impact scoring.
- Mission: show God's love through practical service and map where needs are met, where help is available, and where communities can respond with more positive support.
- Treat every organization as an enterprise partner: canonical identity, service catalog, eligibility, capacity, accessibility, source evidence, verification lifecycle, outcome measures, risk controls, improvement plan, and auditable review history.
- Separate a directory listing, verified availability, a referral, service connection, and a confirmed need met. A pin or referral alone is not an outcome.
- Positive-impact lens: Financial, Psychological / Emotional, Physical, Vocational, and Spiritual. Psychological / Emotional is not a clinical score; Spiritual support must be voluntary and must never be a condition of essential aid.
- Crisis Watch must deliberately identify positive counterweights: helpers, recoveries, generosity, effective programs, and needs met, while retaining verified negative facts and unmet needs.
- Apply fair evidence standards to businesses, nonprofits, churches, public agencies, schools, and other resources. Preserve Christian mission identity without coercing participation or excluding people who need help.

## Domain model decisions

- An iCARE **Lighthouse** is a business/public-facing organization assessed by its public offer, not a physical navigational lighthouse.
- The **Lighthouse Test** has five dimensions (Financial, Psychological/Emotional, Physical, Vocational, Spiritual), a separate Lighthouse score, and a net verdict.
- **Love · Grace · Mercy** service beacons are resource listings, distinct from Lighthouse Test assessments.
- **Crisis Watch** uses the same five impact dimensions and three horizons (24–72 hours, long term, generational echo), with a forgiveness-first rule. No source-backed numerical scoring rubric has been supplied.
- Negative assessments are included constructively and must not become personal attacks.
- Absence from the registry is not proof of a service gap; formal gap classification requires a completed, approved survey.

## Current data baseline

- 8 state packages: IN, IL, KY, OH, MI, WI, MN, IA.
- National county records: 743.
- Existing regional seed: 61 Love · Grace · Mercy service beacons; 12 historical business assessments; 216 directory rows.
- The 12 business scorecards are stored in `data/seed/businesses.json`; the source snapshot is November 2026 and does not include per-business source URLs. Current operating status and independent verification are not established by that file.
- API already exposes `/api/businesses`, `/api/beacons`, `/api/directories`, `/api/grants`, `/api/usa/sources`, `/api/impact/framework`, `/api/lighthouse/assessments`, and live Grants.gov discovery.

## Funding registry in the national portal

- `frontend/usa.html` now renders the eight dated state, regional, and federal opportunity snapshots from `GET /api/usa/research/ledger`, including instrument type, dates, amount, applicant scope, limitations, and official links.
- The source panel now merges national federal/resource directories, the selected state's registered sources, and any applicable regional sources; canonical URLs are deduplicated before rendering.

## Lighthouse map delivery

- The source ledger now contains 19 geocoded business-location records representing 18 distinct businesses: 12 historical scorecards with the original iCARE five-dimension/Lighthouse/Net Verdict data, plus 7 newly discovered candidates awaiting editorial assessment.
- The 7 candidates are unscored. No numerical scores or net verdicts were fabricated. Penny Lane Coffeehouse has two map pins but one business-level assessment. Your Brother's Bookstore has an address conflict; Mayse Farm Market has only proximate geocoding precision; two other candidates have only secondary directory discovery.
- The map renders unscored candidates in a separate neutral style and includes a pending-assessment filter. The scorecard history remains unchanged.



- The national portal now includes an interactive Business Lighthouse Test map at `frontend/usa.html`.
- The map joins `GET /api/lighthouse/assessments` with `GET /api/usa/research/ledger`; it renders the 12 historical scorecards and their location candidates, with positive/negative verdict filters and state filtering.
- All 12 candidates have coordinates and Mapbox feature IDs in the source ledger. Four are rooftop-address geocodes; the others are POI geocodes. This is secondary location resolution only; provider identity/current operation still needs independent verification.
- The browser map uses MapLibre GL JS with OpenStreetMap raster tiles and visible OpenStreetMap attribution. It does not embed the account's unrestricted Mapbox public token.

## Positive impact API

- `GET /api/impact/framework` serves the canonical `docs/positive-impact-framework.json` policy. It validates the framework ID, schema version, and exact five-dimension taxonomy before returning the document.
- API contract test: `test_positive_impact_framework_is_served_from_canonical_policy` in `tests/test_api.py`.
- Current CI is running for the route, test, and audit-ledger commits. Do not report it green until the latest run completes.

## Newly implemented Lighthouse API foundation

- `GET /api/lighthouse/assessments` now exposes the existing 12 historical scorecards with five named dimensions, separate Lighthouse score, net score/verdict, public-offer assessment scope, source dataset, vintage, and explicit status.
- `Business` now persists the state code, assessment vintage, and verification status. Migration: `backend/alembic/versions/0002_business_lighthouse_provenance.py`.
- The seed loader parses the two-letter state from the existing `location` value and stores the November 2026 snapshot vintage. The API does not promote these historic assessments to independently verified current business records.

- Public endpoint `GET /api/usa/research/ledger` exposes the canonical source registry, 50-state progress matrix, business-location discovery candidates, funding opportunity snapshots, and audit events. It is read-only and validates that the ledger contains exactly 50 state rows.
## Source ledger

Canonical source records and research queue are in `data/registry/source-ledger.json`. Search engines are discovery channels, not separate source identities. Deduplicate by canonical publisher URL; append aliases to an existing record. Preserve materially distinct program pages and API endpoints as separate records linked by `related_source_ids`.

The ledger includes initial official federal funding references and official state grant/preservation resources for the eight currently published states. It is not yet a complete 50-state grant catalog.

## National business-discovery sources

- The source ledger now includes B Lab Certified B Corps, U.S. worker cooperatives/democratic workplaces, USDA Local Food Directories (farmers markets, CSAs, food hubs, agritourism, on-farm markets), Main Street America communities, U.S. Treasury certified CDFIs/CIMS mapping, and the OFN CDFI locator.
- These are candidate-discovery sources only. Certification, membership, location, or directory presence does not generate a Lighthouse score or a positive verdict. Candidate records remain unscored until their public offers are reviewed against the five dimensions.

## Registry integrity checkpoint

- Latest deduplication audit: 153 source records, zero duplicate source IDs, zero duplicate canonical URLs, 50 unique state rows with no missing state grant-source registrations, 19 unique geocoded business-location candidates with valid coordinate ranges, 46 unique funding opportunity IDs, and 60 audit events before the latest successful validator CI event was appended.
- The registry's stable `source_id`, `candidate_id`, and `opportunity_id` values are the deduplication keys. Always check the ledger before creating a new record. Run `python scripts/validate_source_ledger.py` before committing registry changes; CI runs the same validator automatically.

## 50-state research tracking

- `data/registry/source-ledger.json` now contains a 50-state coverage matrix with separate progress for state packages, Lighthouse Test business research, Love · Grace · Mercy provider research, and state grant source research.
- 23 states currently have at least one registered state funding source: IN, IL, KY, OH, MI, MN, IA, WI, CA, MA, NV, PA, WV, MO, NY, NC, TN, AL, AK, GA, AZ, LA, and VT. The source ledger contains 55 source records overall and 12 dated funding opportunity snapshots. This is a starting inventory, not a complete grant catalog. The other 27 states remain queued; their absence is not a finding that no grants exist.
- National discovery directories registered: United Way 211 locator, Feeding America member food-bank finder, ACF/OCS Community Action association directory, National CAP Find-a-CAP, NPS SHPO directory, and NCSHPO directory. These locate networks or agencies; they do not independently verify each provider.
- Michigan's Michigan Lighthouse Assistance Program is a physical historic-lighthouse preservation grant, not an iCARE business Lighthouse Test grant. Keep that program and all maritime-heritage data in a separate domain.

## Funding opportunity snapshots (checked 2026-12-25)

The canonical entries are in `data/registry/source-ledger.json`; these are leads, not eligibility determinations:

- **FEMA FY2026 Flood Mitigation Assistance** — opportunity `DHS-26-MT-029-000-98`, closes February 26, 2027; cost share required; local governments apply through their state or territory. See the official notice before building a subapplication.
- **USDA Community Facilities Direct Loan & Grant** — year-round intake for eligible rural essential community facilities; eligible applicants include public bodies, community-based nonprofits, and federally recognized Tribes. Grants are limited and availability-dependent; private commercial/business undertakings are excluded.
- **EPA WIFIA** — rolling letters of interest for eligible drinking-water, wastewater, and stormwater infrastructure. It is loan/credit assistance, not a grant.
- **North Carolina Renew NC Commercial District Revitalization Round 2** — published application window December 22, 2026 through April 20, 2027; confirm eligibility in the current NOFO.
- **Missouri FY2027–28 AmeriCorps State & National** — the published November 6, 2026 application deadline has passed; retained as a closed-cycle source, not an open opportunity.
- **Tennessee Rural Healthcare Access Modernization Program** — source page describes the program but does not establish that an application window is open.

**Michigan SPARC 2027** — up to $4 million for Michigan-based nonprofits expanding youth career development; the official LEO page lists a January 7, 2027, 3:00 p.m. EST deadline through EGrAMS.

**Southeast Crescent Regional Commission FY2027 SEID** — $17.5 million regional grant program across eligible areas of Alabama, Georgia, Mississippi, North Carolina, South Carolina, and Virginia. Pre-applications are due January 29, 2027; full applications are due April 2, 2027, with invitation and state-specific timeline controls.

**Georgia 2027 CHIP** — $10 million program; applications due January 31, 2027. Eligible applicants include qualifying local governments, public authorities, and nonprofits under the program rules.

**Georgia 2027 Supportive Housing NOFO** — application window closes February 17, 2027 at 5:00 p.m. Eastern; confirm full NOFO eligibility and funding amount.

**Arizona AmeriCorps FY2027 state-package** — state submission deadline January 6, 2027; proposals must be submitted as one Arizona package through the Governor's Office of Youth, Faith and Family.

**Louisiana FY2027 Make a Difference CDBG** — eligible non-entitlement municipalities and parishes; due January 20, 2027 at 4:30 p.m. Central.

**Louisiana Local Government Assistance Program** — application window November 2, 2026 through February 26, 2027 for eligible non-entitlement municipalities and parishes.

**Vermont 2027 Land and Water Conservation Fund** — applications due January 31, 2027; eligible municipal, tribal, and state agency applicants; 50% match.

**Oregon STIF Formula Fund** — Oregon Department of Transportation public transportation grant; final application submission deadline January 14, 2027. Applicant qualification and STIF plan rules must be confirmed from ODOT guidance.

**Delaware FY2028 Senior Center Grant-in-Aid** — senior-center and senior-center transportation rounds open January 4, 2027 and close March 12, 2027 at 3:00 p.m. Eastern. The general and veterans rounds closed December 4, 2026.

**Delaware Site Readiness Fund** — rolling applications until funds are exhausted; may provide grants, loans, or other economic assistance to qualified businesses or local governments improving commercial/industrial sites.

**Idaho DEQ FY2028 water funding** — drinking-water and wastewater grant/loan letter of interest due January 8, 2027; top-ranked projects are invited to apply July 1 subject to funding.

**Kansas Rural Health Transformation Program** — Year 2 Emerging Technology ($10 million) closes January 26, 2027; Pathways to Integration ($300,000) closes February 3, 2027. Confirm eligible rural providers and RFA details.

**Maryland Road to Careers FY2027** — $8 million released from a $24 million initiative; awards up to $500,000. Notice of Intent to Apply due January 27, 2027; full application deadline is not yet stated on the official page.

**Mississippi FY2028 Highway Safety Grants** — application deadline January 29, 2027; separate law-enforcement and specialized funding tracks have distinct eligibility.

**Mississippi State and Local Cybersecurity Grant Program** — application release January 4, 2027; Mississippi state deadline February 20, 2027.

**Montana DNRC Irrigation Development Grant** — application deadline January 15, 2027; confirm program-specific applicant eligibility and match.

**Montana Opportunities in Rural Economies Planning Grant** — up to $50,000 matching grant; application window closes December 31, 2026.

**South Carolina Opioid Recovery Fund GPS** — current cycle open December 14, 2026 through January 29, 2027; verify applicant and project requirements in the SCORF guidelines.

Nebraska FY2028 Byrne SCIP and Byrne JAG applications close December 30, 2026 at 5:00 p.m. Central; the notices prohibit extensions and require Euna/AmpliFund submissions. Nebraska SBIR/STTR FY2027 applications run through June 30, 2027 or until funds are exhausted, subject to federal SBIR/STTR qualification and Nebraska activity requirements.

**Florida FFY2026 Small Cities CDBG** — application window December 14, 2026 through January 22, 2027 at 5:00 p.m. Eastern; eligible applicants are non-entitlement units of local government, with program-area-specific open-subgrant conditions.

**Oklahoma DEQ FY2028 community funding** — application window through February 28, 2027; reimbursement grants typically $1,000–$50,000 for eligible public and partner entities.

**Oklahoma TSET Healthy Incentive Grants — school districts** — January 5 through February 4, 2027 at 4:00 p.m. Central; award caps vary by enrollment and school eligibility.

**South Dakota Arts Council FY2028** — applications open January 1, 2027 and close March 1, 2027 for eligible South Dakota artists and nonprofits.

**South Dakota FY2027 Opioid Settlement** — $12 million statewide share across prevention, treatment, and recovery categories; RFP-specific deadlines are not consolidated in the public PDF.

**South Dakota Deadwood Fund** — historic-property restoration/rehabilitation grants of $1,000–$25,000 due February 1, 2027 with 1:1 match. This is heritage preservation, not iCARE's business Lighthouse Test funding.

**New Hampshire 2027 CDBG Microenterprise** — deadline February 5, 2027 at 4:00 p.m. Eastern; eligible municipal/county applicants may use nonprofit subrecipients; entitlement communities are excluded.

**Texas FY2028 Public Safety / Criminal Justice grant programs** — application window December 14, 2026 through February 12, 2027; individual program applicant classes differ.

**Texas HHS CFO RTS Initiative 2** — procurement HHS0017518 deadline January 8, 2027; confirm the full solicitation's instrument and applicant scope.

**Wyoming Healthy Wyoming Community Grants** — deadline January 29, 2027 at 5:00 p.m. Mountain; $2,591,204 total program funding.

**Wyoming Education Trust Fund** — school district applications January 5 through March 5, 2027; up to $50,000 per district.

**Utah FY2027 Economic Assistance Grant** — $4.5 million allocation, awards up to $200,000 for qualifying Utah for-profit and nonprofit businesses; current application window not confirmed.

All deadlines and status must be refreshed from the official opportunity page before an applicant acts.

## Active research queues

- All 50 states: Lighthouse Test candidates — `queue.us.all-states.lighthouse-test-businesses`.
- All 50 states: Love · Grace · Mercy service beacons — `queue.us.all-states.love-grace-mercy-beacons`.
- All 50 states: state grant sources — `queue.us.all-states.state-grants`.
- Federal: funding programs, notices, APIs, and application systems — `queue.us.federal-grants`.
- Regional daily news: Crisis Watch source and review workflow — `queue.us.crisis-watch`.

## Engineering gaps (do not represent as done)

1. Add migration-backed Lighthouse assessment, evidence, reviewer, revision, and audit-event tables.
2. Add multi-tenant organization boundaries and role/permission enforcement.
3. Add evidence review and independent verification workflow; public facilities must be opt-in.
4. Add sourced geocoding and PostGIS storage; never invent point coordinates.
5. Add map layers for service beacons, business assessments, proposals, approved survey coverage/gaps, and funding projects.
6. Implement state-specific research ingestion and source freshness checks for all 50 states.
7. Implement official grant program and opportunity adapters beyond Grants.gov search; preserve distinction between grants, loans, tax credits, and technical assistance.
8. Implement Crisis Watch news ingestion, deduplication, editorial review, impact/horizon narratives, and corrections. Numerical scoring remains undefined until approved.
9. Provision production PostgreSQL/PostGIS, TLS, secrets, hosting, backups, monitoring, and deployment target before claiming production deployment.

## Repository change policy

- Shared schemas, API code, docs, workflows, and national source registry: commit directly to `main`.
- Each individual state's state-specific records/sources/resources/code: one dedicated state branch, then PR to `main`.
- Never create shared-code feature branches unless the user changes this rule.
- No secrets in repository. No unverified records promoted to verified.
- No fabricated scores, coordinates, eligibility, access, or source coverage.

## Audit trail

Every session must append a timestamped event to `data/registry/source-ledger.json` recording:
- event ID, actor/workflow, action, exact scope and source IDs;
- source URLs and evidence/limitations;
- records created/updated and duplicate decisions;
- commit SHA, CI run IDs, tests and outcomes;
- unresolved work and next queue items.

The git commit history plus this ledger is the durable restart checkpoint. This document is a handoff aid, not a substitute for repository history or source evidence.
