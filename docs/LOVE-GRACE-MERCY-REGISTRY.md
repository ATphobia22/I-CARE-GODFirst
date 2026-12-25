# Love · Grace · Mercy national beacon registry

## Legacy Tri-State snapshot

The registry builder imports two version-controlled legacy snapshots:

- 61 legacy beacon records, reported by the original iCARE app as verified.
- 216 legacy directory records.

The deterministic builder merges exact name/state/town/address identities into 259 entities while retaining all 277 source records. Sixty-one entities have coordinates. Pillar-candidate counts overlap: 45 Love, 112 Grace, and 96 Mercy. An entity may have more than one candidate pillar when its public offer spans more than one kind of help.

The original seed export does not preserve a per-beacon verification date or evidence URL. The registry therefore records the 61-beacon claim as legacy_snapshot_reported_verified but sets every legacy entity's enterprise_verification_status to pending_reverification. The 216 directory records retain their old source status and dates as provenance only. None of these values is silently promoted to current enterprise verification.

## Pillar candidates

- Love: food access, food pantries, grocery and meal provision.
- Grace: faith anchors, learning, youth and purpose, community centers, and other community-building resources.
- Mercy: housing and aid, family support, care and counseling, seniors and veterans.

The builder uses legacy category labels and directory text to produce discovery candidates. These labels require editorial confirmation before publication as a Love, Grace, or Mercy beacon. An organization may contribute to more than one pillar. The builder never assigns Lighthouse scores, dimension scores, or net verdicts.

## Current API

GET /api/love-grace-mercy/registry exposes the legacy snapshot and only those new service_beacon submissions that have passed two independent reviews and opted into public listing. Filters include pillar, state_code, geocoded_only, include_legacy, and include_enterprise.

A new service_beacon submission must specify beacon_pillar as Love, Grace, or Mercy. It remains pending until two distinct tenant reviewers approve it. Public facilities also require explicit opt-in and a consent evidence URL.

## Regenerate and validate

Run:

    python scripts/build_lgm_registry.py
    python scripts/build_lgm_registry.py --check

The builder uses stable identity keys, preserves source provenance, and is checked by CI against the committed registry. Check data/registry/source-ledger.json before adding another directory or source connector so the same work is not duplicated.
