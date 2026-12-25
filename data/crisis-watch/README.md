# Crisis Watch — regional news discovery inbox

This directory is the persistent, version-controlled discovery queue for iCARE Crisis Watch. A daily GitHub Actions workflow queries the GDELT DOC 2.0 API across four U.S. regions and two balanced discovery themes:

- Hard-story signals: disasters, displacement, layoffs, overdose, contamination, utility interruption, and related community stressors.
- Positive-opportunity signals: grants, new clinics, food access, volunteers, workforce training, community facilities, recovery programs, and local investment.

Each unique article is stored once under stories using a SHA-256-derived stable ID. Daily run manifests under runs record new IDs, duplicate matches, invalid records, and query failures. The index records each ingestion run.

## Editorial safeguards

Ingestion is discovery only. It does not verify a story, assign a Lighthouse score, or determine the impact of a story. New articles remain pending editorial review with all five impact dimensions, all three planning horizons, and numeric scores unset.

The five dimensions remain Financial, Psychological/Emotional, Physical, Vocational, and Spiritual. The three horizons remain immediate 24–72 hours, long-term, and generational echo. An editor must add evidence, counterweights, context, and the forgiveness principle during review. A regional query match is not proof that an event occurred in a particular state; each record labels its geography as regional-query-only until independently verified.

GDELT is an aggregator, not the original publisher. Open the original article, verify its publication date and claims, and preserve corrections or context before editorial publication. A story may be excluded, corrected, or rejected; ingestion does not make it a public finding.

## Deduplication and restart

Run locally:

    python scripts/ingest_crisis_watch.py
    python scripts/validate_crisis_watch.py

The validator checks stable story IDs, normalized source URLs, duplicate article URLs, run-to-story references, and the no-auto-scoring invariant. Check this directory and the project save-state document before adding a manual story or creating a second feed connector.

*Look for what hurts, and also for who is helping.*
