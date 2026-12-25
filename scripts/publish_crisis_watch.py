"""Publish the latest regional Crisis Watch run into the configured iCARE API."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_INPUT_DIR = ROOT / "data" / "crisis-watch"


def build_import_batch(input_dir: Path) -> list[dict[str, Any]]:
    index_path = input_dir / "index.json"
    if not index_path.exists():
        return []
    index = json.loads(index_path.read_text(encoding="utf-8"))
    runs = index.get("runs", [])
    if not isinstance(runs, list) or not runs:
        return []
    latest = runs[-1]
    run_id = latest.get("run_id") if isinstance(latest, dict) else None
    if not isinstance(run_id, str):
        raise ValueError("latest Crisis Watch index entry has no run_id")
    run_path = input_dir / "runs" / f"{run_id}.json"
    run = json.loads(run_path.read_text(encoding="utf-8"))
    story_ids = run.get("matched_story_ids")
    if not isinstance(story_ids, list):
        raise ValueError("latest Crisis Watch run has no matched_story_ids array")
    stories: list[dict[str, Any]] = []
    for story_id in story_ids:
        if not isinstance(story_id, str) or len(story_id) != 24:
            raise ValueError(f"invalid story ID in latest run: {story_id!r}")
        path = input_dir / "stories" / f"{story_id}.json"
        story = json.loads(path.read_text(encoding="utf-8"))
        stories.append(
            {
                "story_id": story["story_id"],
                "source_url": story["source_url"],
                "publisher_domain": story["publisher_domain"],
                "headline": story["headline"],
                "published_at_utc": story.get("published_at_utc"),
                "region": story["region"],
                "search_theme": story["search_theme"],
                "query_state_codes": story["query_state_codes"],
                "geographic_attribution": story["geographic_attribution"],
                "last_seen_at_utc": story["last_seen_at_utc"],
                "query_matches": story["query_matches"],
            }
        )
    return stories


def publish_latest_run(
    input_dir: Path,
    api_base_url: str,
    admin_token: str,
    timeout: float = 30.0,
) -> dict[str, int]:
    stories = build_import_batch(input_dir)
    if not stories:
        return {"submitted": 0, "batches": 0}
    endpoint = f"{api_base_url.rstrip('/')}/api/admin/crisis-watch/import"
    submitted = 0
    batches = 0
    for offset in range(0, len(stories), 250):
        batch = stories[offset : offset + 250]
        body = json.dumps({"stories": batch}).encode("utf-8")
        request = Request(
            endpoint,
            data=body,
            headers={
                "X-Admin-Token": admin_token,
                "Accept": "application/json",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        with urlopen(request, timeout=timeout) as response:
            result = json.loads(response.read().decode("utf-8"))
        submitted += int(result.get("received", 0))
        batches += 1
    return {"submitted": submitted, "batches": batches}


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Sync the latest Crisis Watch discovery run to the persistent iCARE API."
    )
    parser.add_argument("--input-dir", type=Path, default=DEFAULT_INPUT_DIR)
    args = parser.parse_args()
    api_base_url = os.environ.get("ICARE_API_BASE_URL", "").strip()
    admin_token = os.environ.get("ICARE_ADMIN_TOKEN", "")
    if not api_base_url or not admin_token:
        print(
            "Crisis Watch API sync skipped: ICARE_API_BASE_URL and ICARE_ADMIN_TOKEN are required.",
            file=sys.stderr,
        )
        return 2
    try:
        result = publish_latest_run(args.input_dir, api_base_url, admin_token)
    except (OSError, ValueError, KeyError, HTTPError, URLError, TimeoutError) as exc:
        print(f"Crisis Watch API sync failed: {exc}", file=sys.stderr)
        return 1
    print(
        f"Crisis Watch API sync complete: submitted={result['submitted']}, "
        f"batches={result['batches']}."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
