# Crisis Watch — daily discovery and human editorial publication

## Discovery pipeline

The daily workflow is .github/workflows/crisis-watch-daily.yml. It runs on a daily schedule, can be dispatched manually from GitHub Actions, and also runs when the ingestion pipeline itself changes on main.

The ingestion script queries the public GDELT DOC 2.0 API across four U.S. regions (Northeast, Midwest, South, West) and two balanced themes:

- Hard-story signals: disasters, displacement, layoffs, overdose, contamination, utility interruption, and related community stressors.
- Positive-opportunity signals: grants, new clinics, food access, volunteers, workforce training, community facilities, recovery programs, and local investment.

Each region/theme query uses a one-day time window and a bounded result count. Article URLs are normalized to remove common tracking parameters. A SHA-256-derived story ID prevents duplicate article records. Story files are stored once under data/crisis-watch/stories; each run is recorded under data/crisis-watch/runs and indexed in data/crisis-watch/index.json.

A regional query match is not proof that a story occurred in a specific state. The record uses geographic_attribution=regional_query_match_only and preserves the state codes included in the query. The original publisher must be checked before any story is approved.

## No automatic scores

Ingestion never assigns Lighthouse scores, Crisis Watch numerical scores, impact levels, or a net verdict. New stories remain pending_editorial_review with all five impact dimensions and all three planning horizons unset.

The editor must review:

1. Financial
2. Psychological / Emotional
3. Physical
4. Vocational
5. Spiritual

Each dimension receives a qualitative impact level (none, low, moderate, high, critical, or unknown) and evidence. These are qualitative labels, not a numerical score.

The editor must also address all three horizons:

- immediate_24_72h
- long_term
- generational_echo

The review requires evidence URLs, an accountability context, a completed positive-counterweight scan, and acknowledgement of the forgiveness principle. Positive counterweights may be an empty list only when the reviewer confirms that the scan was completed and no sufficiently evidenced counterweight was found.

## Two-editor publication gate

The database stores the imported article and append-only editorial reviews. An editor credential is tenant-scoped. One editor approval moves the story to awaiting_independent_review. Two distinct editor approvals publish it. A rejection finalizes it as rejected; a revision request keeps it out of the public feed.

- POST /api/admin/crisis-watch/import: admin-only idempotent import from the versioned discovery inbox.
- GET /api/crisis-watch/inbox: tenant-scoped editor queue.
- POST /api/crisis-watch/stories/{story_id}/reviews: qualitative five-dimension and three-horizon review.
- GET /api/crisis-watch/stories: public feed of stories approved by two distinct editors.

The public feed returns the two independent assessments and evidence. It does not generate a numeric score or a net verdict.

## Database synchronization

The daily workflow always commits the versioned evidence inbox to the repository. To synchronize new and updated stories into the deployed PostgreSQL review database, configure these GitHub repository Actions secrets:

- ICARE_API_BASE_URL: the deployed API origin, for example the HTTPS origin without a trailing path.
- ICARE_ADMIN_TOKEN: the same high-entropy secret configured as ADMIN_TOKEN by the API deployment.

If either secret is absent, the workflow deliberately skips database synchronization and retains the versioned inbox. This is not represented as a successful database import. Configure both only after the production API is deployed and reachable over HTTPS.

## Re-run and deduplication

Run locally:

    python scripts/ingest_crisis_watch.py
    python scripts/validate_crisis_watch.py
    python scripts/publish_crisis_watch.py

The publisher requires ICARE_API_BASE_URL and ICARE_ADMIN_TOKEN. The validator checks canonical URLs, unique story IDs, run-to-story references, and the no-auto-scoring invariant. Existing editorial decisions are preserved when an article appears in a later run.
