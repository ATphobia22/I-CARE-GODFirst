# Provider verification, Love · Grace · Mercy, and coverage-gap governance

This document defines the operational rules implemented by the governance API. The source of truth is the tenant-scoped PostgreSQL database and its audit-event table.

## Identity and tenant boundaries

An administrator provisions an organization with POST /api/admin/tenants, then issues scoped credentials with POST /api/admin/tenants/{tenant_id}/credentials. Supported roles are submitter, reviewer, coverage_reviewer, and editor.

Credential responses show the bearer token once. Only a SHA-256 hash is stored. Revocation is available at POST /api/admin/tenants/{tenant_id}/credentials/{credential_id}/revoke. Revocation is audited and immediately blocks subsequent requests. Every reviewer query and review write is constrained to the credential's tenant. A tenant cannot enumerate or review another tenant's records.

Admin operations require the ADMIN_TOKEN environment variable in the X-Admin-Token header. Do not store production tokens in source control.

## Provider and beacon submissions

POST /api/provider-submissions accepts business_lighthouse, service_beacon, or public_facility candidates. A service_beacon must name exactly one pillar: Love, Grace, or Mercy. County GEOIDs must have a state FIPS prefix matching state_code. Coordinates must be supplied as a valid latitude/longitude pair. At least one source URL is required.

Every submission starts in pending_review. A public facility must have public_facility=true, opt_in_public_listing=true, and an opt_in_evidence_url. The consent reference is visible only to tenant reviewers and is never included in the public verified-provider response.

Provider verification requires two distinct reviewer identities to approve. A rejection finalizes the candidate as rejected; a revision request records needs_revision. The database enforces one review per reviewer per submission. No candidate becomes public merely because it was submitted or because it has coordinates.

- GET /api/provider-submissions: tenant-scoped reviewer/editor queue.
- POST /api/provider-submissions/{submission_id}/reviews: evidence-backed approve, reject, or request_revision.
- GET /api/providers/verified: only independently verified and explicitly opted-in public providers.
- GET /api/love-grace-mercy/registry: legacy snapshot candidates plus enterprise-verified service beacons, with filters for pillar, state, and geocoded records.

The legacy records and new enterprise records are returned with distinct record_origin and current_enterprise_status values. A legacy snapshot claim is never silently promoted to current enterprise verification.

## Coverage surveys and service-gap findings

POST /api/coverage-surveys requires a state and county GEOID, topic, bounded scope, methodology, search radius, source URLs, limitations, and a start/end period. A survey is evidence of research activity, not proof of a service gap.

Two distinct coverage_reviewer identities must approve a survey with decision approve_gap before it appears in GET /api/coverage-gaps. A rejection produces not_approved; a revision request produces revision_requested. The database enforces distinct reviewer identities. An empty directory, a distance threshold, or missing provider data never creates a coverage gap automatically.

## Audit history

Tenant creation, credential issuance and revocation, provider submissions and reviews, coverage survey submissions and reviews, and Crisis Watch imports and reviews append audit events. Application workflows do not expose update or delete routes for audit events. Database administrators must still protect the database and backups with access controls and retention policies.

## Current operational limits

- Two independent approvals are required; reviewers should be organizationally independent and disclose conflicts.
- Evidence URLs are stored as references; the system does not guarantee that external pages remain available.
- Provider status, capacity, eligibility, opening hours, and geographic service boundaries require periodic re-verification.
- A public facility's consent evidence must be reviewed by the human reviewers; the API cannot infer that a checkbox alone represents valid authorization.
- No numerical Lighthouse scoring rubric is inferred from the qualitative submission or verification process.
