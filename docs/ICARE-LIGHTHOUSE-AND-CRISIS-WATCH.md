# iCARE Lighthouse Test, Love · Grace · Mercy, and Crisis Watch

## Canonical meaning

In iCARE, a **lighthouse** is a business or public-facing organization evaluated by the Lighthouse Test: does its public offer, simply by being present, lift the people around it? It is not a physical Coast Guard lighthouse. Physical navigational lights and historic light stations, if ever indexed, belong in a separate maritime/heritage dataset and must not be counted as iCARE community lighthouses.

The existing family snapshot contains two related but distinct concepts:

1. **Love · Grace · Mercy community beacons** — service organizations and resources that help people with food, provision, housing, health, recovery, family support, education, faith/community connection, and benevolence. The original regional snapshot records 61 beacons across 22 towns.
2. **Business Lighthouse Test assessments** — editorial assessments of a business's type and public offer. The November 2026 seed snapshot contains 12 businesses and their five dimension scores, separate Lighthouse score, average, and net verdict in `data/seed/businesses.json`.

Do not collapse these into a single category. A service beacon is a resource listing; a Lighthouse Test is an assessment. A single organization may eventually have both records, linked by stable entity ID, but neither record substitutes for the other.

## GodFirst positive community impact operating standard

The complete, machine-readable operating framework is `docs/positive-impact-framework.json`. It is the canonical policy for the Christian mission, enterprise operating model, five dimensions, Love · Grace · Mercy resource taxonomy, needs-met lifecycle, Crisis Watch horizons, positive-counterweight scan, privacy safeguards, and impact reporting.

The platform is designed to operate with Fortune 500 discipline: canonical organization records, deduplication, evidence provenance, independent verification, role-based controls, service and outcome measures, issue resolution, continuous improvement, and auditable decision history. The standard is applied to businesses, nonprofits, churches, public agencies, schools, and community programs—not just commercial businesses.

The goal is not merely to map places that exist. It is to distinguish a resource being listed from a person being connected to help, and from a need being confirmed as met. The lifecycle is `need_identified → resource_discovered → eligibility_confirmed → referral_offered → referral_accepted_with_consent → service_connected → need_partially_met | need_met_confirmed`, with follow-up and unable-to-connect outcomes. A map pin or referral alone never counts as a need met.

The five dimensions are used as a common lens for public-offer and community-impact assessment. Psychological / Emotional is about dignity, belonging, trust, hope, safety, and social connection; it is not a clinical mental-health score. Spiritual impact includes voluntary faith, prayer, pastoral care, meaning, service, and community connection; essential help must never be conditional on religious participation. Every negative assessment must be evidence-based, non-shaming, open to correction, and paired with constructive alternatives and improvement opportunities.

## Lighthouse Test contract

Every assessment uses exactly these five dimensions on the source snapshot's 0–100 scale:

- Financial
- Psychological / Emotional
- Physical
- Vocational
- Spiritual

It also stores a separate **Lighthouse score** and **Net verdict**. The score dimensions and Lighthouse score are not interchangeable. Preserve the source's net average and verdict as supplied; do not silently recalculate or change historical scores.

The assessment evaluates the business's **type and public offer**, not the character, private life, motives, or worth of its owner or employees. The score is an editorial judgment, not a customer rating, clinical finding, legal finding, or verified fact about every transaction.

Negative assessments remain visible with context and a constructive purpose: identify where the public offer may be harmful and surface more positive nearby options. Do not shame, harass, target, or infer personal conduct from an organization-level assessment. Provide a clear correction/review pathway before publishing a disputed assessment.

The provided source material does not define the internal numerical scoring rubric or weighting method. Therefore the system must preserve supplied scores and record the evidence/reviewer rationale for new assessments; it must not claim that a formula is source-authorized until the owner supplies or approves that rubric.

## Crisis Watch contract

Crisis Watch is a daily regional news scan. Each reviewed story is assessed across the same five impact dimensions:

- Financial
- Psychological / Emotional
- Physical
- Vocational
- Spiritual

Each story is considered across three planning horizons:

1. **Right now — first 24–72 hours:** immediate safety, food, shelter, urgent needs, who can show up, and the nearest relevant verified beacon.
2. **Long term:** effects on work, health, stability, and hope over approximately the next year; identify interventions that can change the trajectory.
3. **Generational echo:** what children and future generations may carry forward, including fear or trust, shame or belonging, and the implications for generational integrity.

The guiding rule is forgiveness and being forgiven: **a mistake is not a person's whole story**. Reports should lead with what heals, restores, protects, and helps next. Focus on verified events, impacts, systems, and constructive actions—not a person's face, humiliation, or permanent identity.

The source material does not provide a numerical Crisis Watch scoring rubric. Do not invent one or present an editorial narrative rating as a source-defined score.

## Verification and coverage safeguards

- New community beacons and Lighthouse Test candidates are proposals until evidence review is complete.
- Independent verification is required before a public record is marked verified.
- Public facilities are opt-in; do not imply endorsement or participation.
- A business score is an editorial assessment of its public offer, not an independent facility verification.
- An absent listing is not proof that a service is absent.
- A formal service gap requires a completed, scoped, independently reviewed and approved survey, with date, service taxonomy, search radius/geography, source coverage, and limitations recorded.
- Record source URL, publisher, access date, evidence excerpt, geographic scope, record-level confidence, reviewer, and review history.
- Do not infer operating status, access, eligibility, coordinates, service area, ownership, or grant availability.

The national portal's `frontend/usa.html` now renders the historical 12-business Lighthouse Test map by joining the typed assessment API to the geocoded entity-discovery records in the research ledger. The map filters by state and positive/negative net verdict. It displays the scorecard vintage and secondary geocoding precision so the map does not imply independent verification.

## Map behavior

The iCARE map should distinguish:
- Love · Grace · Mercy service beacons;
- assessed business lighthouses, with positive/negative verdict visibly framed as editorial public-offer assessments;
- proposed/unverified records, which must not look verified;
- approved survey coverage and documented gaps;
- funding sources and projects as separate map layers.

Only render a pin when coordinates are sourced or geocoded through an auditable process and the location has an adequate confidence status. If the source supplies only a town or county, show an area-level record or a locality label rather than a false point coordinate. Distance rings (5/10/15 miles) are discovery aids, not proof of service coverage or eligibility.

The national source ledger also tracks state-specific discovery progress independently across all 50 states. National 211, food-bank, and Community Action directories are discovery infrastructure, not proof of local provider availability. A state portal may be comprehensive, agency-specific, or only a directory; its limitations are stored with its source record.

## Funding model

Keep distinct funding instruments and lifecycle stages:
1. Discover official program/source.
2. Verify the current notice, applicant eligibility, geography, match, allowable costs, and deadline.
3. Build and review a project record, including need evidence, budget, partners, outcomes, and approvals.
4. Track submission, award/decline, compliance, reporting, and closeout.

Grants.gov and state grant portals are discovery/administration sources. USDA Community Facilities may include direct loans and grants. EPA WIFIA is loan financing, not a general-purpose grant. FEMA mitigation programs have program-specific eligibility, cost-share, and declaration rules. Never label a loan, tax credit, or technical-assistance program as a grant.

## Data and source registry

- `GET /api/lighthouse/assessments` exposes the historical scorecards as typed records, with state, five explicit dimensions, separate Lighthouse score, net score/verdict, assessment scope, and historical/incomplete status.
- Migration `0002` adds business state and assessment provenance; `scripts/seed.py` now preserves the state code from each seed `location` and records the November 2026 source vintage.
- Existing historical business scorecards remain in `data/seed/businesses.json`.
- Existing Love · Grace · Mercy service beacons remain in `data/seed/beacons.json`.
- Canonical source IDs and source deduplication rules are in `data/registry/source-ledger.json`.
- Every source addition or verification change must append an audit event to that ledger (or a future append-only audit store) and update the research queue status.
- Canonical source identity is based on publisher + normalized canonical URL. Preserve separate endpoint/download records when they are materially distinct.
- Do not duplicate a source under another name merely because it was found through another search engine. Add discovery aliases and coverage metadata to the existing source ID.

## Current known baseline

- Repository: `ATphobia22/I-CARE-GODFirst`
- Baseline main commit before this registry update: `520a14f5e0e55c5b01846d000f0253c3c170d2db`
- Published national geography packages: IN, IL, KY, OH, MI, WI, MN, IA (8 states).
- Existing regional seed: 61 service beacons, 12 Lighthouse Test business scorecards, 216 directory rows.
- Existing API: `GET /api/businesses`, `GET /api/beacons`, `GET /api/directories`, `GET /api/grants`, `GET /api/usa/sources`, `GET /api/usa/funding/search`.
- The current source snapshot does not contain source URLs for all 12 historical business scorecards. Do not claim their current operation or independent verification based solely on that snapshot.
- The backend's current `Business` record is not yet a full multi-tenant, reviewer-attributed, immutable Lighthouse assessment record. This document is the semantic contract; persistent workflow and geospatial storage remain engineering work.

## Restart and handoff protocol

At the beginning of every resumed session:
1. Read this file and `data/registry/source-ledger.json`.
2. Read the latest Git commit and audit events.
3. Search the ledger by canonical URL, source ID, state code, and normalized entity name before starting discovery.
4. Continue only queue items not marked complete; do not treat `in_progress` as complete.
5. Append an audit event with source IDs, URLs, state, results, commit SHA, tests, and unresolved blockers.
6. Do not report a task complete until evidence and tests support that status.
