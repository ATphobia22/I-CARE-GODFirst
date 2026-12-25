"""Public read-only endpoint for the canonical GodFirst impact standard."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException

router = APIRouter(prefix="/api/impact", tags=["positive-impact"])
FRAMEWORK_PATH = Path(__file__).resolve().parents[3] / "docs" / "positive-impact-framework.json"


def load_positive_impact_framework() -> dict[str, Any]:
    """Load and minimally validate the version-controlled canonical framework."""
    try:
        document = json.loads(FRAMEWORK_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise HTTPException(
            status_code=503,
            detail="positive impact framework is temporarily unavailable",
        ) from exc
    if (
        not isinstance(document, dict)
        or document.get("framework_id") != "icare-godfirst-positive-community-impact"
        or document.get("schema_version") != "1.0.0"
        or not isinstance(document.get("five_dimensions"), list)
    ):
        raise HTTPException(
            status_code=503,
            detail="positive impact framework failed integrity validation",
        )
    dimension_ids = {
        item.get("id")
        for item in document["five_dimensions"]
        if isinstance(item, dict)
    }
    required_dimensions = {
        "financial",
        "psychological_emotional",
        "physical",
        "vocational",
        "spiritual",
    }
    if dimension_ids != required_dimensions:
        raise HTTPException(
            status_code=503,
            detail="positive impact framework has an invalid dimension taxonomy",
        )
    return document


@router.get("/framework")
def get_positive_impact_framework() -> dict[str, Any]:
    """Return the canonical, version-controlled GodFirst operating framework."""
    return load_positive_impact_framework()
