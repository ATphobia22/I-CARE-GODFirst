"""Daily GDELT news discovery for human-reviewed iCARE Crisis Watch."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
from urllib.request import Request, urlopen


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT_DIR = ROOT / "data" / "crisis-watch"
GDELT_API_URL = "https://api.gdeltproject.org/api/v2/doc/doc"
USER_AGENT = "iCARE-GodFirst-CrisisWatch/1.0 (https://github.com/ATphobia22/I-CARE-GODFirst)"
STATE_NAMES = {
    "AL": "Alabama", "AK": "Alaska", "AZ": "Arizona", "AR": "Arkansas",
    "CA": "California", "CO": "Colorado", "CT": "Connecticut", "DE": "Delaware",
    "FL": "Florida", "GA": "Georgia", "HI": "Hawaii", "ID": "Idaho",
    "IL": "Illinois", "IN": "Indiana", "IA": "Iowa", "KS": "Kansas",
    "KY": "Kentucky", "LA": "Louisiana", "ME": "Maine", "MD": "Maryland",
    "MA": "Massachusetts", "MI": "Michigan", "MN": "Minnesota", "MS": "Mississippi",
    "MO": "Missouri", "MT": "Montana", "NE": "Nebraska", "NV": "Nevada",
    "NH": "New Hampshire", "NJ": "New Jersey", "NM": "New Mexico", "NY": "New York",
    "NC": "North Carolina", "ND": "North Dakota", "OH": "Ohio", "OK": "Oklahoma",
    "OR": "Oregon", "PA": "Pennsylvania", "RI": "Rhode Island", "SC": "South Carolina",
    "SD": "South Dakota", "TN": "Tennessee", "TX": "Texas", "UT": "Utah",
    "VT": "Vermont", "VA": "Virginia", "WA": "Washington", "WV": "West Virginia",
    "WI": "Wisconsin", "WY": "Wyoming",
}
REGIONS = {
    "Northeast": ["CT", "ME", "MA", "NH", "RI", "VT", "NJ", "NY", "PA"],
    "Midwest": ["IL", "IN", "IA", "KS", "MI", "MN", "MO", "NE", "ND", "OH", "SD", "WI"],
    "South": [
        "DE", "MD", "VA", "WV", "KY", "TN", "NC", "SC",
        "GA", "FL", "AL", "MS", "AR", "LA", "OK", "TX",
    ],
    "West": ["AK", "AZ", "CA", "CO", "HI", "ID", "MT", "NV", "NM", "OR", "UT", "WA", "WY"],
}
THEMES = {
    "hard_story": [
        "flood", "wildfire", "tornado", "hurricane", "eviction", "layoffs",
        "overdose", "contamination", "food insecurity", "housing insecurity",
        "power outage", "water emergency", "school closure", "disaster recovery",
    ],
    "positive_opportunity": [
        "grant awarded", "community clinic", "food bank", "food pantry", "volunteer",
        "community garden", "job training", "workforce development", "small business",
        "community center", "recovery program", "housing opened", "funding awarded",
        "donation", "community reopening",
    ],
}


def canonicalize_url(url: str) -> str:
    """Normalize article URLs so tracking parameters do not create duplicate records."""
    parsed = urlsplit(url.strip())
    if parsed.scheme.lower() not in {"http", "https"} or not parsed.netloc:
        raise ValueError(f"article URL must use http or https: {url!r}")
    host = parsed.netloc.lower()
    if (parsed.scheme.lower() == "https" and host.endswith(":443")):
        host = host[:-4]
    if parsed.scheme.lower() == "http" and host.endswith(":80"):
        host = host[:-3]
    path = parsed.path or "/"
    if path != "/":
        path = path.rstrip("/")
    query_pairs = []
    for key, value in parse_qsl(parsed.query, keep_blank_values=True):
        lowered = key.lower()
        if (
            lowered.startswith("utm_")
            or lowered in {"fbclid", "gclid", "mc_cid", "mc_eid", "igshid"}
        ):
            continue
        query_pairs.append((key, value))
    query = urlencode(sorted(query_pairs))
    return urlunsplit((parsed.scheme.lower(), host, path, query, ""))


def _parse_published_at(value: object) -> str | None:
    if not isinstance(value, str) or not value:
        return None
    try:
        parsed = datetime.strptime(value, "%Y%m%dT%H%M%SZ").replace(tzinfo=timezone.utc)
    except ValueError:
        return None
    return parsed.isoformat().replace("+00:00", "Z")


def _article_story_id(source_url: str) -> str:
    return hashlib.sha256(source_url.encode("utf-8")).hexdigest()[:24]


def normalize_article(
    article: dict[str, Any],
    region: str,
    theme: str,
    state_codes: list[str],
    collected_at: datetime,
) -> dict[str, Any]:
    """Convert a GDELT record to an unscored, provenance-bearing review candidate."""
    raw_url = article.get("url")
    title = article.get("title")
    if not isinstance(raw_url, str) or not isinstance(title, str) or not title.strip():
        raise ValueError("GDELT article requires a URL and non-empty title")
    source_url = canonicalize_url(raw_url)
    host = urlsplit(source_url).netloc
    domain = article.get("domain")
    publisher = domain.strip().lower() if isinstance(domain, str) and domain.strip() else host
    return {
        "story_id": _article_story_id(source_url),
        "source_provider": "GDELT DOC 2.0 API",
        "source_url": source_url,
        "publisher_domain": publisher,
        "headline": title.strip(),
        "published_at_utc": _parse_published_at(article.get("seendate")),
        "source_country": article.get("sourcecountry"),
        "language": article.get("language"),
        "region": region,
        "search_theme": theme,
        "query_state_codes": state_codes,
        "geographic_attribution": "regional_query_match_only",
        "ingested_at_utc": collected_at.isoformat().replace("+00:00", "Z"),
        "last_seen_at_utc": collected_at.isoformat().replace("+00:00", "Z"),
        "query_matches": [{"region": region, "theme": theme}],
        "editorial_status": "pending_editorial_review",
        "reviewer_id": None,
        "reviewed_at_utc": None,
        "impact_dimensions": None,
        "planning_horizons": None,
        "positive_counterweights": [],
        "forgiveness_principle_acknowledged": False,
        "accountability_context": None,
        "numeric_scores": None,
    }


def _write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        mode="w",
        encoding="utf-8",
        dir=path.parent,
        prefix=f".{path.name}.",
        suffix=".tmp",
        delete=False,
    ) as handle:
        json.dump(payload, handle, ensure_ascii=False, indent=2, sort_keys=True)
        handle.write("\n")
        temporary_path = Path(handle.name)
    os.replace(temporary_path, path)


def ingest_articles(
    output_dir: Path,
    articles: list[tuple[dict[str, Any], str, str, list[str]]],
    now: datetime | None = None,
    failed_queries: list[dict[str, str]] | None = None,
    query_count: int | None = None,
) -> dict[str, Any]:
    """Persist new unique articles and append a durable ingestion-run record."""
    collected_at = now or datetime.now(timezone.utc)
    if collected_at.tzinfo is None:
        raise ValueError("ingestion timestamp must be timezone-aware")
    stories_dir = output_dir / "stories"
    runs_dir = output_dir / "runs"
    stories_dir.mkdir(parents=True, exist_ok=True)
    runs_dir.mkdir(parents=True, exist_ok=True)

    seen_ids: set[str] = set()
    new_ids: list[str] = []
    duplicate_count = 0
    invalid_count = 0
    for article, region, theme, state_codes in articles:
        try:
            candidate = normalize_article(
                article,
                region,
                theme,
                state_codes,
                collected_at,
            )
        except ValueError:
            invalid_count += 1
            continue
        story_id = str(candidate["story_id"])
        story_path = stories_dir / f"{story_id}.json"
        if story_id in seen_ids:
            existing = json.loads(story_path.read_text(encoding="utf-8"))
            matches = existing.get("query_matches", [])
            match = candidate["query_matches"][0]
            if match not in matches:
                matches.append(match)
            existing["query_matches"] = matches
            existing["last_seen_at_utc"] = candidate["last_seen_at_utc"]
            _write_json(story_path, existing)
            duplicate_count += 1
            continue
        seen_ids.add(story_id)
        if story_path.exists():
            existing = json.loads(story_path.read_text(encoding="utf-8"))
            matches = existing.get("query_matches", [])
            match = candidate["query_matches"][0]
            if match not in matches:
                matches.append(match)
            existing["query_matches"] = matches
            existing["last_seen_at_utc"] = candidate["last_seen_at_utc"]
            _write_json(story_path, existing)
            duplicate_count += 1
        else:
            _write_json(story_path, candidate)
            new_ids.append(story_id)

    run_id_base = collected_at.strftime("%Y%m%dT%H%M%SZ")
    run_id = run_id_base
    suffix = 1
    while (runs_dir / f"{run_id}.json").exists():
        suffix += 1
        run_id = f"{run_id_base}-{suffix}"
    status = "partial" if failed_queries else "complete"
    run_record = {
        "run_id": run_id,
        "generated_at_utc": collected_at.isoformat().replace("+00:00", "Z"),
        "source_provider": "GDELT DOC 2.0 API",
        "status": status,
        "query_count": query_count,
        "article_matches_processed": len(articles),
        "new_story_count": len(new_ids),
        "duplicate_match_count": duplicate_count,
        "invalid_article_count": invalid_count,
        "new_story_ids": new_ids,
        "matched_story_ids": sorted(seen_ids),
        "failed_queries": failed_queries or [],
    }
    _write_json(runs_dir / f"{run_id}.json", run_record)

    index_path = output_dir / "index.json"
    if index_path.exists():
        index = json.loads(index_path.read_text(encoding="utf-8"))
    else:
        index = {"schema_version": 1, "runs": []}
    index["generated_at_utc"] = run_record["generated_at_utc"]
    index["runs"].append(
        {
            "run_id": run_id,
            "generated_at_utc": run_record["generated_at_utc"],
            "status": status,
            "new_story_count": len(new_ids),
            "duplicate_match_count": duplicate_count,
            "invalid_article_count": invalid_count,
        }
    )
    _write_json(index_path, index)
    return {
        **run_record,
        "run_file": str(runs_dir / f"{run_id}.json"),
        "index_file": str(index_path),
    }


def build_query(region: str, state_codes: list[str], theme: str) -> str:
    if region not in REGIONS or theme not in THEMES:
        raise ValueError("unknown region or query theme")
    state_terms = " OR ".join(f'"{STATE_NAMES[code]}"' for code in state_codes)
    topic_terms = " OR ".join(
        f'"{term}"' if " " in term else term for term in THEMES[theme]
    )
    return f"sourcecountry:US ({state_terms}) ({topic_terms})"


def fetch_articles(
    query: str,
    max_records: int = 30,
    timeout: float = 35.0,
) -> list[dict[str, Any]]:
    """Fetch one GDELT DOC article-list page with bounded transient-error retry."""
    params = {
        "query": query,
        "mode": "ArtList",
        "format": "json",
        "maxrecords": max_records,
        "sort": "DateDesc",
        "timespan": "1d",
    }
    request_url = f"{GDELT_API_URL}?{urlencode(params)}"
    last_error: Exception | None = None
    for attempt in range(3):
        request = Request(
            request_url,
            headers={"Accept": "application/json", "User-Agent": USER_AGENT},
        )
        try:
            with urlopen(request, timeout=timeout) as response:
                payload = json.loads(response.read().decode("utf-8"))
            articles = payload.get("articles")
            if not isinstance(articles, list):
                raise ValueError("GDELT response did not contain an articles array")
            return [article for article in articles if isinstance(article, dict)]
        except HTTPError as exc:
            last_error = exc
            if exc.code != 429 and exc.code < 500:
                break
            if attempt < 2:
                time.sleep(2 ** attempt)
        except (URLError, TimeoutError, ValueError, json.JSONDecodeError) as exc:
            last_error = exc
            if attempt < 2:
                time.sleep(2 ** attempt)
    raise RuntimeError(f"GDELT query failed after three attempts: {last_error}") from last_error


def run_daily_ingestion(
    output_dir: Path = DEFAULT_OUTPUT_DIR,
    max_records: int = 30,
    now: datetime | None = None,
) -> dict[str, Any]:
    collected_at = now or datetime.now(timezone.utc)
    batches: list[tuple[dict[str, Any], str, str, list[str]]] = []
    failed_queries: list[dict[str, str]] = []
    successful_queries = 0
    for region, state_codes in REGIONS.items():
        for theme in THEMES:
            query = build_query(region, state_codes, theme)
            try:
                articles = fetch_articles(query, max_records=max_records)
                successful_queries += 1
                batches.extend(
                    (article, region, theme, state_codes) for article in articles
                )
            except RuntimeError as exc:
                failed_queries.append(
                    {
                        "region": region,
                        "theme": theme,
                        "error": str(exc),
                    }
                )
    if successful_queries == 0:
        raise RuntimeError("all regional GDELT queries failed; no run was recorded")
    result = ingest_articles(
        output_dir,
        batches,
        now=collected_at,
        failed_queries=failed_queries,
        query_count=successful_queries,
    )
    result["query_count"] = successful_queries
    result["failed_query_count"] = len(failed_queries)
    result["article_matches_processed"] = len(batches)
    return result


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Ingest regional US news leads for human-reviewed iCARE Crisis Watch."
    )
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    parser.add_argument("--max-records", type=int, default=30, choices=range(1, 101))
    args = parser.parse_args()
    try:
        result = run_daily_ingestion(args.output_dir, args.max_records)
    except (OSError, ValueError, RuntimeError) as exc:
        print(f"Crisis Watch ingestion failed: {exc}", file=sys.stderr)
        return 1
    print(
        "Crisis Watch ingestion "
        f"{result['status']}: new={result['new_story_count']}, "
        f"matches={result['article_matches_processed']}, "
        f"duplicates={result['duplicate_match_count']}, "
        f"failed_queries={result['failed_query_count']}, run={result['run_id']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
