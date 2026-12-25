"""Validate Crisis Watch article provenance, deduplication, and unscored review state."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.ingest_crisis_watch import STATE_NAMES, canonicalize_url  # noqa: E402


def _read_json(path: Path) -> dict[str, Any]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ValueError(f"{path} must contain a JSON object")
    return payload


def validate_crisis_watch(root: Path) -> list[str]:
    errors: list[str] = []
    stories_dir = root / "stories"
    runs_dir = root / "runs"
    story_files = sorted(stories_dir.glob("*.json")) if stories_dir.exists() else []
    run_files = sorted(runs_dir.glob("*.json")) if runs_dir.exists() else []
    story_ids: set[str] = set()
    canonical_urls: dict[str, str] = {}

    for path in story_files:
        try:
            story = _read_json(path)
        except (OSError, json.JSONDecodeError, ValueError) as exc:
            errors.append(f"invalid story file {path.name}: {exc}")
            continue
        story_id = story.get("story_id")
        if not isinstance(story_id, str) or path.stem != story_id:
            errors.append(f"story filename and story_id do not match: {path.name}")
            continue
        if story_id in story_ids:
            errors.append(f"duplicate story_id: {story_id}")
        story_ids.add(story_id)

        source_url = story.get("source_url")
        if not isinstance(source_url, str):
            errors.append(f"story {story_id} has no source_url")
            continue
        try:
            canonical = canonicalize_url(source_url)
        except ValueError:
            errors.append(f"story {story_id} has an invalid source_url")
            continue
        if canonical != source_url:
            errors.append(f"story {story_id} source_url is not canonical")
        if canonical in canonical_urls:
            errors.append(
                f"duplicate canonical article URL: {story_id} and {canonical_urls[canonical]}"
            )
        else:
            canonical_urls[canonical] = story_id

        if story.get("source_provider") != "GDELT DOC 2.0 API":
            errors.append(f"story {story_id} has an unexpected source_provider")
        if story.get("editorial_status") == "pending_editorial_review":
            if story.get("numeric_scores") is not None:
                errors.append(f"unreviewed story contains numeric scores: {story_id}")
            if story.get("impact_dimensions") is not None:
                errors.append(f"unreviewed story contains dimension assessments: {story_id}")
            if story.get("planning_horizons") is not None:
                errors.append(f"unreviewed story contains planning horizons: {story_id}")
            if story.get("reviewer_id") is not None or story.get("reviewed_at_utc") is not None:
                errors.append(f"unreviewed story contains reviewer metadata: {story_id}")
        if story.get("geographic_attribution") != "regional_query_match_only":
            errors.append(f"story {story_id} has an unsupported geographic attribution")
        if not isinstance(story.get("query_state_codes"), list):
            errors.append(f"story {story_id} is missing query_state_codes")
        elif any(code not in STATE_NAMES for code in story["query_state_codes"]):
            errors.append(f"story {story_id} contains an unknown query state code")
        if not isinstance(story.get("query_matches"), list):
            errors.append(f"story {story_id} query_matches must be an array")
        if not isinstance(story.get("positive_counterweights"), list):
            errors.append(f"story {story_id} positive_counterweights must be an array")

    for path in run_files:
        try:
            run = _read_json(path)
        except (OSError, json.JSONDecodeError, ValueError) as exc:
            errors.append(f"invalid ingestion run {path.name}: {exc}")
            continue
        if run.get("run_id") != path.stem:
            errors.append(f"run filename and run_id do not match: {path.name}")
        if run.get("status") not in {"complete", "partial"}:
            errors.append(f"run {path.stem} has an invalid status")
        for field in ("matched_story_ids", "new_story_ids"):
            values = run.get(field)
            if not isinstance(values, list):
                errors.append(f"run {path.stem} {field} must be an array")
                continue
            for story_id in values:
                if story_id not in story_ids:
                    errors.append(
                        f"run {path.stem} references missing story_id {story_id}"
                    )

    index_path = root / "index.json"
    if index_path.exists():
        try:
            index = _read_json(index_path)
            if index.get("schema_version") != 1:
                errors.append("Crisis Watch index schema_version must be 1")
            indexed_runs = index.get("runs")
            if not isinstance(indexed_runs, list):
                errors.append("Crisis Watch index runs must be an array")
            else:
                for entry in indexed_runs:
                    run_id = entry.get("run_id") if isinstance(entry, dict) else None
                    if not isinstance(run_id, str) or not (runs_dir / f"{run_id}.json").exists():
                        errors.append(f"Crisis Watch index references missing run {run_id}")
        except (OSError, json.JSONDecodeError, ValueError) as exc:
            errors.append(f"invalid Crisis Watch index: {exc}")

    return errors


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Validate Crisis Watch article provenance, duplicates, and review status."
    )
    parser.add_argument(
        "--root",
        type=Path,
        default=ROOT / "data" / "crisis-watch",
    )
    args = parser.parse_args()
    errors = validate_crisis_watch(args.root)
    if errors:
        print(f"Crisis Watch validation failed with {len(errors)} error(s):", file=sys.stderr)
        for error in errors:
            print(f"- {error}", file=sys.stderr)
        return 1
    stories_dir = args.root / "stories"
    stories = len(list(stories_dir.glob("*.json"))) if stories_dir.exists() else 0
    runs_dir = args.root / "runs"
    runs = len(list(runs_dir.glob("*.json"))) if runs_dir.exists() else 0
    print(f"Crisis Watch validation passed: stories={stories}, runs={runs}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
