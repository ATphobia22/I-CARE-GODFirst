"""Pydantic response models + pagination envelope."""

from __future__ import annotations

from typing import Any, Generic, TypeVar

from pydantic import BaseModel, ConfigDict

T = TypeVar("T")


class Page(BaseModel, Generic[T]):
    items: list[T]
    total: int
    limit: int
    offset: int


class BeaconOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    category: str | None = None
    address: str | None = None
    town: str | None = None
    state: str | None = None
    zip: str | None = None
    county: str | None = None
    lat: float | None = None
    lng: float | None = None
    phone: str | None = None
    website: str | None = None
    description: str | None = None
    verified: bool = False
    as_of: str | None = None


class DirectoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    category: str | None = None
    subcategory: str | None = None
    county: str | None = None
    state: str | None = None
    town: str | None = None
    address: str | None = None
    phone: str | None = None
    website: str | None = None
    source_name: str | None = None
    source_url: str | None = None
    status: str | None = None
    verified_on: str | None = None
    in_icare_already: bool = False
    notes: str | None = None
    verified: bool = False  # derived: status == "verified" and verified_on set


class TownOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    name: str
    state: str
    county: str | None = None
    nearest_beacon_miles: float | None = None
    within10: bool = False


class CountyOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    county: str
    state: str
    seat: str | None = None
    url: str | None = None
    hazard: str | None = None
    doing_json: Any | None = None
    needs_json: Any | None = None


class GrantOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    agency: str | None = None
    jurisdiction: str | None = None
    category: str | None = None
    who: str | None = None
    detail: str | None = None
    url: str | None = None


class BusinessOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    kind: str | None = None
    orientation: str | None = None
    town: str | None = None
    state: str | None = None
    offers: str | None = None
    dims_json: Any | None = None
    lighthouse: bool = False
    avg: float | None = None
    verdict: str | None = None
    assessment_as_of: str | None = None
    verification_status: str = "historical_snapshot_unverified"


class LighthouseAssessmentOut(BaseModel):
    """Editorial assessment of a public offer, not an owner or customer review."""

    id: int
    name: str
    kind: str | None = None
    town: str | None = None
    state: str | None = None
    public_offer: str | None = None
    dimensions: dict[str, float | None]
    lighthouse_score: float | None = None
    net_score: float | None = None
    net_verdict: str | None = None
    assessment_as_of: str | None = None
    assessment_scope: str = "public_offer_editorial_assessment"
    assessment_status: str
    verification_status: str
    source_dataset: str = "data/seed/businesses.json"


class CaseOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    period: str | None = None
    gi_score: float | None = None
    risk: str | None = None
    anchor: str | None = None
    diagnosis: str | None = None


class ProposalOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    town: str | None = None
    county: str | None = None
    concept: str | None = None
    model: str | None = None
    why: str | None = None


class SourceOut(BaseModel):
    dataset: str
    source: str | None = None
    source_url: str | None = None
    source_domain: str | None = None
    as_of: str | None = None
    count: int


class ThinnestOut(BaseModel):
    """One of the four thinnest-coverage towns (data/seed/thinnest.json).

    Read-only, served straight from the seed file at runtime — no table.
    `nearest_beacon_miles` is the distance to the nearest mapped beacon.
    """

    name: str
    nearest_beacon_miles: float | None = None
