"""Tenant-scoped provider verification and evidence-approved coverage surveys."""

from __future__ import annotations

import hashlib
import json
import secrets
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Literal
from uuid import uuid4

from fastapi import APIRouter, Depends, Header, HTTPException, Query
from pydantic import AnyHttpUrl, BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..config import settings
from ..db import get_db
from ..models import (
    AuditEvent,
    CoverageSurvey,
    CoverageSurveyReview,
    CrisisStory,
    CrisisStoryReview,
    ProviderReview,
    ProviderSubmission,
    Tenant,
    TenantCredential,
)
from ..services.geography import haversine_km

router = APIRouter(tags=["governance"])
STATE_FIPS_BY_CODE = {
    "AL": "01", "AK": "02", "AZ": "04", "AR": "05", "CA": "06",
    "CO": "08", "CT": "09", "DE": "10", "FL": "12", "GA": "13",
    "HI": "15", "ID": "16", "IL": "17", "IN": "18", "IA": "19",
    "KS": "20", "KY": "21", "LA": "22", "ME": "23", "MD": "24",
    "MA": "25", "MI": "26", "MN": "27", "MS": "28", "MO": "29",
    "MT": "30", "NE": "31", "NV": "32", "NH": "33", "NJ": "34",
    "NM": "35", "NY": "36", "NC": "37", "ND": "38", "OH": "39",
    "OK": "40", "OR": "41", "PA": "42", "RI": "44", "SC": "45",
    "SD": "46", "TN": "47", "TX": "48", "UT": "49", "VT": "50",
    "VA": "51", "WA": "53", "WV": "54", "WI": "55", "WY": "56",
}


class TenantCreate(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    slug: str = Field(pattern=r"^[a-z0-9](?:[a-z0-9-]{0,78}[a-z0-9])?$")


class CredentialCreate(BaseModel):
    reviewer_id: str = Field(min_length=2, max_length=120)
    role: Literal["submitter", "reviewer", "coverage_reviewer", "editor"]


class ProviderSubmissionCreate(BaseModel):
    entity_type: Literal["business_lighthouse", "service_beacon", "public_facility"]
    beacon_pillar: Literal["Love", "Grace", "Mercy"] | None = None
    name: str = Field(min_length=2, max_length=255)
    category: str | None = Field(default=None, max_length=128)
    state_code: str | None = Field(default=None, pattern=r"^[A-Z]{2}$")
    county_geoid: str | None = Field(default=None, pattern=r"^\d{5}$")
    address: str | None = Field(default=None, max_length=255)
    town: str | None = Field(default=None, max_length=128)
    website: AnyHttpUrl | None = None
    phone: str | None = Field(default=None, max_length=64)
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    description: str | None = Field(default=None, max_length=5000)
    source_urls: list[AnyHttpUrl] = Field(min_length=1, max_length=20)
    public_facility: bool = False
    opt_in_public_listing: bool = False
    opt_in_evidence_url: AnyHttpUrl | None = None
    contact_email: str | None = Field(
        default=None,
        max_length=254,
        pattern=r"^[^\s@]+@[^\s@]+\.[^\s@]+$",
    )

    @model_validator(mode="after")
    def validate_geography_and_opt_in(self) -> "ProviderSubmissionCreate":
        if (self.latitude is None) != (self.longitude is None):
            raise ValueError("latitude and longitude must be supplied together")
        if self.public_facility and not self.opt_in_public_listing:
            raise ValueError("public facilities require explicit opt-in to public listing")
        if self.public_facility and self.opt_in_evidence_url is None:
            raise ValueError("public facilities require a consent evidence URL")
        if self.entity_type == "public_facility" and not self.public_facility:
            raise ValueError("entity_type public_facility requires public_facility=true")
        if self.entity_type == "service_beacon" and self.beacon_pillar is None:
            raise ValueError("service_beacon submissions require a Love, Grace, or Mercy pillar")
        if self.entity_type != "service_beacon" and self.beacon_pillar is not None:
            raise ValueError("beacon_pillar is only valid for service_beacon submissions")
        if self.state_code and self.county_geoid:
            expected = STATE_FIPS_BY_CODE.get(self.state_code)
            if expected is None or self.county_geoid[:2] != expected:
                raise ValueError("county_geoid state prefix does not match state_code")
        return self


class ProviderReviewCreate(BaseModel):
    decision: Literal["approve", "reject", "request_revision"]
    evidence_urls: list[AnyHttpUrl] = Field(min_length=1, max_length=20)
    rationale: str = Field(min_length=12, max_length=5000)


class CoverageSurveyCreate(BaseModel):
    state_code: str = Field(pattern=r"^[A-Z]{2}$")
    county_geoid: str = Field(pattern=r"^\d{5}$")
    topic: str = Field(min_length=3, max_length=160)
    scope: str = Field(min_length=20, max_length=5000)
    methodology: str = Field(min_length=20, max_length=5000)
    search_radius_miles: float = Field(ge=0, le=500)
    source_urls: list[AnyHttpUrl] = Field(min_length=1, max_length=50)
    limitations: str = Field(min_length=10, max_length=5000)
    survey_period_start: date
    survey_period_end: date

    @model_validator(mode="after")
    def validate_survey_scope(self) -> "CoverageSurveyCreate":
        if self.county_geoid[:2] != STATE_FIPS_BY_CODE[self.state_code]:
            raise ValueError("county_geoid state prefix does not match state_code")
        if self.survey_period_end < self.survey_period_start:
            raise ValueError("survey_period_end must not precede survey_period_start")
        return self


class CoverageSurveyReviewCreate(BaseModel):
    decision: Literal["approve_gap", "reject_gap", "request_revision"]
    evidence_urls: list[AnyHttpUrl] = Field(min_length=1, max_length=50)
    rationale: str = Field(min_length=20, max_length=5000)


class CrisisStoryImportItem(BaseModel):
    story_id: str = Field(pattern=r"^[0-9a-f]{24}$")
    source_url: AnyHttpUrl
    publisher_domain: str = Field(min_length=3, max_length=255)
    headline: str = Field(min_length=5, max_length=1000)
    published_at_utc: str | None = Field(default=None, max_length=32)
    region: Literal["Northeast", "Midwest", "South", "West"]
    search_theme: Literal["hard_story", "positive_opportunity"]
    query_state_codes: list[str] = Field(min_length=1, max_length=16)
    geographic_attribution: Literal["regional_query_match_only"]
    last_seen_at_utc: str = Field(min_length=20, max_length=32)
    query_matches: list[dict[str, str]] = Field(default_factory=list, max_length=20)

    @model_validator(mode="after")
    def validate_state_codes(self) -> "CrisisStoryImportItem":
        if any(code not in STATE_FIPS_BY_CODE for code in self.query_state_codes):
            raise ValueError("query_state_codes contains an unknown state code")
        return self


class CrisisStoryImportBatch(BaseModel):
    stories: list[CrisisStoryImportItem] = Field(min_length=1, max_length=250)


class DimensionAssessment(BaseModel):
    impact_level: Literal["none", "low", "moderate", "high", "critical", "unknown"]
    evidence: str = Field(min_length=20, max_length=5000)


class PositiveCounterweight(BaseModel):
    description: str = Field(min_length=10, max_length=1000)
    source_url: AnyHttpUrl


class CrisisStoryReviewCreate(BaseModel):
    decision: Literal["approve", "reject", "request_revision"]
    impact_dimensions: dict[str, DimensionAssessment]
    planning_horizons: dict[str, str]
    positive_counterweights: list[PositiveCounterweight] = Field(
        default_factory=list,
        max_length=50,
    )
    positive_counterweight_scan_completed: bool
    forgiveness_principle_acknowledged: bool
    accountability_context: str = Field(min_length=20, max_length=5000)
    evidence_urls: list[AnyHttpUrl] = Field(min_length=1, max_length=50)
    rationale: str = Field(min_length=20, max_length=5000)

    @model_validator(mode="after")
    def validate_editorial_requirements(self) -> "CrisisStoryReviewCreate":
        expected_dimensions = {
            "financial",
            "psychological_emotional",
            "physical",
            "vocational",
            "spiritual",
        }
        expected_horizons = {
            "immediate_24_72h",
            "long_term",
            "generational_echo",
        }
        if set(self.impact_dimensions) != expected_dimensions:
            raise ValueError("all five iCARE impact dimensions must be assessed exactly once")
        if set(self.planning_horizons) != expected_horizons:
            raise ValueError("all three planning horizons must be assessed exactly once")
        if any(len(note.strip()) < 20 for note in self.planning_horizons.values()):
            raise ValueError("each planning horizon requires at least 20 characters of analysis")
        if not self.positive_counterweight_scan_completed:
            raise ValueError("the positive counterweight scan must be completed")
        if not self.forgiveness_principle_acknowledged:
            raise ValueError("the forgiveness principle must be acknowledged")
        return self


class ReviewerContext(BaseModel):
    model_config = ConfigDict(arbitrary_types_allowed=True)

    tenant_id: str
    reviewer_id: str
    role: str


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _require_admin(x_admin_token: str | None) -> None:
    if not settings.admin_token:
        raise HTTPException(status_code=503, detail="admin disabled: ADMIN_TOKEN is not configured")
    if not x_admin_token or not secrets.compare_digest(x_admin_token, settings.admin_token):
        raise HTTPException(status_code=401, detail="valid X-Admin-Token required")


def _reviewer_context(
    authorization: str | None,
    db: Session,
) -> ReviewerContext:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="tenant-scoped bearer credential required")
    token = authorization.removeprefix("Bearer ").strip()
    if len(token) < 32:
        raise HTTPException(status_code=401, detail="invalid tenant credential")
    credential = (
        db.query(TenantCredential)
        .filter(
            TenantCredential.token_hash == _hash_token(token),
            TenantCredential.revoked_at.is_(None),
        )
        .first()
    )
    if credential is None:
        raise HTTPException(status_code=401, detail="invalid or revoked tenant credential")
    tenant = db.get(Tenant, credential.tenant_id)
    if tenant is None or tenant.status != "active":
        raise HTTPException(status_code=403, detail="tenant is inactive")
    return ReviewerContext(
        tenant_id=credential.tenant_id,
        reviewer_id=credential.reviewer_id,
        role=credential.role,
    )


def _require_role(context: ReviewerContext, roles: set[str]) -> None:
    if context.role not in roles:
        raise HTTPException(
            status_code=403,
            detail="credential role is not permitted for this action",
        )


def _public_tenant(db: Session) -> Tenant:
    tenant = db.get(Tenant, "public")
    if tenant is None:
        tenant = Tenant(id="public", name="Public community submissions", slug="public")
        db.add(tenant)
        db.flush()
    return tenant


def _submission_tenant(
    authorization: str | None,
    db: Session,
) -> tuple[str, str]:
    if authorization:
        context = _reviewer_context(authorization, db)
        return context.tenant_id, context.reviewer_id
    tenant = _public_tenant(db)
    return tenant.id, "public_submitter"


def _audit(
    db: Session,
    tenant_id: str | None,
    actor_id: str,
    action: str,
    object_type: str,
    object_id: str,
    details: dict[str, object],
) -> None:
    db.add(
        AuditEvent(
            tenant_id=tenant_id,
            actor_id=actor_id,
            action=action,
            object_type=object_type,
            object_id=object_id,
            details_json=json.dumps(details, ensure_ascii=False, sort_keys=True),
        )
    )


def _provider_payload(row: ProviderSubmission, review_count: int) -> dict[str, object]:
    return {
        "submission_id": row.id,
        "tenant_id": row.tenant_id,
        "entity_type": row.entity_type,
        "beacon_pillar": row.beacon_pillar,
        "name": row.name,
        "category": row.category,
        "state_code": row.state_code,
        "county_geoid": row.county_geoid,
        "address": row.address,
        "town": row.town,
        "website": row.website,
        "phone": row.phone,
        "latitude": row.latitude,
        "longitude": row.longitude,
        "description": row.description,
        "source_urls": json.loads(row.source_urls_json),
        "public_facility": row.public_facility,
        "opt_in_public_listing": row.opt_in_public_listing,
        "status": row.status,
        "review_count": review_count,
        "created_at": row.created_at.isoformat(),
        "verified_at": row.verified_at.isoformat() if row.verified_at else None,
    }


def _survey_payload(row: CoverageSurvey, review_count: int) -> dict[str, object]:
    return {
        "survey_id": row.id,
        "tenant_id": row.tenant_id,
        "state_code": row.state_code,
        "county_geoid": row.county_geoid,
        "topic": row.topic,
        "scope": row.scope,
        "methodology": row.methodology,
        "search_radius_miles": row.search_radius_miles,
        "source_urls": json.loads(row.source_urls_json),
        "limitations": row.limitations,
        "survey_period_start": row.survey_period_start,
        "survey_period_end": row.survey_period_end,
        "status": row.status,
        "review_count": review_count,
        "approved_at": row.approved_at.isoformat() if row.approved_at else None,
    }


@router.post("/api/admin/tenants", status_code=201)
def create_tenant(
    payload: TenantCreate,
    x_admin_token: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    _require_admin(x_admin_token)
    if db.query(Tenant).filter(Tenant.slug == payload.slug).first():
        raise HTTPException(status_code=409, detail="tenant slug already exists")
    row = Tenant(name=payload.name.strip(), slug=payload.slug)
    db.add(row)
    db.flush()
    _audit(db, row.id, "admin", "tenant_created", "tenant", row.id, {"slug": row.slug})
    db.commit()
    return {"tenant_id": row.id, "name": row.name, "slug": row.slug, "status": row.status}


@router.post("/api/admin/tenants/{tenant_id}/credentials", status_code=201)
def create_tenant_credential(
    tenant_id: str,
    payload: CredentialCreate,
    x_admin_token: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    _require_admin(x_admin_token)
    tenant = db.get(Tenant, tenant_id)
    if tenant is None:
        raise HTTPException(status_code=404, detail="tenant not found")
    token = secrets.token_urlsafe(48)
    row = TenantCredential(
        tenant_id=tenant_id,
        reviewer_id=payload.reviewer_id.strip(),
        role=payload.role,
        token_hash=_hash_token(token),
    )
    db.add(row)
    db.flush()
    _audit(
        db,
        tenant_id,
        "admin",
        "tenant_credential_created",
        "tenant_credential",
        row.id,
        {"reviewer_id": row.reviewer_id, "role": row.role},
    )
    db.commit()
    return {
        "credential_id": row.id,
        "tenant_id": tenant_id,
        "reviewer_id": row.reviewer_id,
        "role": row.role,
        "token": token,
        "token_disclosure": "shown_once; only its SHA-256 hash is stored",
    }


@router.post("/api/provider-submissions", status_code=201)
def submit_provider(
    payload: ProviderSubmissionCreate,
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    tenant_id, actor_id = _submission_tenant(authorization, db)
    row = ProviderSubmission(
        tenant_id=tenant_id,
        entity_type=payload.entity_type,
        beacon_pillar=payload.beacon_pillar,
        name=payload.name.strip(),
        category=payload.category,
        state_code=payload.state_code,
        county_geoid=payload.county_geoid,
        address=payload.address,
        town=payload.town,
        website=str(payload.website) if payload.website else None,
        phone=payload.phone,
        latitude=payload.latitude,
        longitude=payload.longitude,
        description=payload.description,
        source_urls_json=json.dumps([str(url) for url in payload.source_urls]),
        public_facility=payload.public_facility,
        opt_in_public_listing=payload.opt_in_public_listing,
        opt_in_evidence_url=(
            str(payload.opt_in_evidence_url) if payload.opt_in_evidence_url else None
        ),
        contact_email=payload.contact_email,
        status="pending_review",
    )
    db.add(row)
    db.flush()
    if (
        row.latitude is not None
        and row.longitude is not None
        and db.get_bind().dialect.name == "postgresql"
    ):
        db.execute(
            text(
                "INSERT INTO provider_geographies (submission_id, location) "
                "VALUES (:submission_id, "
                "ST_SetSRID(ST_MakePoint(:longitude, :latitude), 4326)::geography) "
                "ON CONFLICT (submission_id) DO UPDATE "
                "SET location = EXCLUDED.location, updated_at = now()"
            ),
            {
                "submission_id": row.id,
                "longitude": row.longitude,
                "latitude": row.latitude,
            },
        )
    _audit(
        db,
        tenant_id,
        actor_id,
        "provider_submission_created",
        "provider_submission",
        row.id,
        {
            "entity_type": row.entity_type,
            "public_facility": row.public_facility,
            "opt_in_public_listing": row.opt_in_public_listing,
        },
    )
    db.commit()
    return _provider_payload(row, 0)


@router.get("/api/provider-submissions")
def list_provider_submissions(
    authorization: str | None = Header(default=None),
    status: str | None = Query(default=None, max_length=40),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    context = _reviewer_context(authorization, db)
    _require_role(context, {"reviewer", "editor"})
    query = db.query(ProviderSubmission).filter(
        ProviderSubmission.tenant_id == context.tenant_id
    )
    if status:
        query = query.filter(ProviderSubmission.status == status)
    total = query.count()
    rows = query.order_by(ProviderSubmission.created_at.desc()).limit(limit).offset(offset).all()
    items = []
    for row in rows:
        count = db.query(ProviderReview).filter(
            ProviderReview.submission_id == row.id,
            ProviderReview.tenant_id == context.tenant_id,
        ).count()
        item = _provider_payload(row, count)
        items.append(
            {
                **item,
                "contact_email": row.contact_email,
                "opt_in_evidence_url": row.opt_in_evidence_url,
            }
        )
    return {"items": items, "total": total, "limit": limit, "offset": offset}


@router.post("/api/provider-submissions/{submission_id}/reviews")
def review_provider_submission(
    submission_id: str,
    payload: ProviderReviewCreate,
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    context = _reviewer_context(authorization, db)
    _require_role(context, {"reviewer", "editor"})
    row = db.query(ProviderSubmission).filter(
        ProviderSubmission.id == submission_id,
        ProviderSubmission.tenant_id == context.tenant_id,
    ).first()
    if row is None:
        raise HTTPException(status_code=404, detail="provider submission not found")
    if row.status in {"verified", "rejected"}:
        raise HTTPException(status_code=409, detail="provider submission is already finalized")
    review = ProviderReview(
        tenant_id=context.tenant_id,
        submission_id=row.id,
        reviewer_id=context.reviewer_id,
        decision=payload.decision,
        evidence_urls_json=json.dumps([str(url) for url in payload.evidence_urls]),
        rationale=payload.rationale.strip(),
    )
    db.add(review)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="reviewer has already reviewed this submission",
        ) from exc

    approvals = db.query(ProviderReview).filter(
        ProviderReview.submission_id == row.id,
        ProviderReview.tenant_id == context.tenant_id,
        ProviderReview.decision == "approve",
    ).count()
    rejections = db.query(ProviderReview).filter(
        ProviderReview.submission_id == row.id,
        ProviderReview.tenant_id == context.tenant_id,
        ProviderReview.decision == "reject",
    ).count()
    if rejections:
        row.status = "rejected"
    elif approvals >= 2:
        row.status = "verified"
        row.verified_at = _now()
    elif payload.decision == "request_revision":
        row.status = "needs_revision"
    elif approvals == 1:
        row.status = "awaiting_independent_review"
    else:
        row.status = "pending_review"

    row.updated_at = _now()
    _audit(
        db,
        context.tenant_id,
        context.reviewer_id,
        "provider_review_recorded",
        "provider_submission",
        row.id,
        {"decision": payload.decision, "status": row.status},
    )
    db.commit()
    return _provider_payload(row, approvals + rejections)


@router.get("/api/providers/verified")
def list_public_verified_providers(
    state_code: str | None = Query(default=None, pattern=r"^[A-Z]{2}$"),
    entity_type: Literal["business_lighthouse", "service_beacon", "public_facility"] | None = None,
    beacon_pillar: Literal["Love", "Grace", "Mercy"] | None = None,
    latitude: float | None = Query(default=None, ge=-90, le=90),
    longitude: float | None = Query(default=None, ge=-180, le=180),
    radius_km: float = Query(default=25, ge=0.1, le=500),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    if (latitude is None) != (longitude is None):
        raise HTTPException(
            status_code=422,
            detail="latitude and longitude must be supplied together",
        )
    query = db.query(ProviderSubmission).filter(
        ProviderSubmission.status == "verified",
        ProviderSubmission.opt_in_public_listing.is_(True),
    )
    if state_code:
        query = query.filter(ProviderSubmission.state_code == state_code)
    if entity_type:
        query = query.filter(ProviderSubmission.entity_type == entity_type)
    if beacon_pillar:
        query = query.filter(ProviderSubmission.beacon_pillar == beacon_pillar)

    distances: dict[str, float] = {}
    if latitude is not None and longitude is not None:
        if db.get_bind().dialect.name == "postgresql":
            spatial_rows = db.execute(
                text(
                    "SELECT submission_id, "
                    "ST_Distance(location, "
                    "ST_SetSRID(ST_MakePoint(:longitude, :latitude), 4326)::geography) "
                    "/ 1000.0 AS distance_km "
                    "FROM provider_geographies "
                    "WHERE ST_DWithin(location, "
                    "ST_SetSRID(ST_MakePoint(:longitude, :latitude), 4326)::geography, "
                    ":radius_meters) "
                    "ORDER BY distance_km"
                ),
                {
                    "longitude": longitude,
                    "latitude": latitude,
                    "radius_meters": radius_km * 1000,
                },
            ).all()
            distances = {str(row[0]): float(row[1]) for row in spatial_rows}
            if not distances:
                return {"items": [], "total": 0, "limit": limit, "offset": offset}
            query = query.filter(ProviderSubmission.id.in_(list(distances)))
            rows = query.all()
            rows.sort(key=lambda row: distances[row.id])
        else:
            rows = query.all()
            nearby: list[tuple[float, ProviderSubmission]] = []
            for row in rows:
                if row.latitude is None or row.longitude is None:
                    continue
                distance = haversine_km(
                    latitude,
                    longitude,
                    row.latitude,
                    row.longitude,
                )
                if distance <= radius_km:
                    nearby.append((distance, row))
            nearby.sort(key=lambda item: item[0])
            distances = {row.id: distance for distance, row in nearby}
            rows = [row for _, row in nearby]
        total = len(rows)
        page_rows = rows[offset : offset + limit]
    else:
        total = query.count()
        page_rows = (
            query.order_by(ProviderSubmission.name)
            .limit(limit)
            .offset(offset)
            .all()
        )

    items = []
    for row in page_rows:
        item = _provider_payload(row, 2)
        item.pop("tenant_id", None)
        if row.id in distances:
            item["distance_km"] = round(distances[row.id], 3)
        items.append(item)
    return {"items": items, "total": total, "limit": limit, "offset": offset}


@router.post("/api/coverage-surveys", status_code=201)
def submit_coverage_survey(
    payload: CoverageSurveyCreate,
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    tenant_id, actor_id = _submission_tenant(authorization, db)
    row = CoverageSurvey(
        tenant_id=tenant_id,
        state_code=payload.state_code,
        county_geoid=payload.county_geoid,
        topic=payload.topic.strip(),
        scope=payload.scope.strip(),
        methodology=payload.methodology.strip(),
        search_radius_miles=payload.search_radius_miles,
        source_urls_json=json.dumps([str(url) for url in payload.source_urls]),
        limitations=payload.limitations.strip(),
        survey_period_start=payload.survey_period_start.isoformat(),
        survey_period_end=payload.survey_period_end.isoformat(),
        status="survey_submitted",
    )
    db.add(row)
    db.flush()
    _audit(
        db,
        tenant_id,
        actor_id,
        "coverage_survey_submitted",
        "coverage_survey",
        row.id,
        {"state_code": row.state_code, "county_geoid": row.county_geoid, "topic": row.topic},
    )
    db.commit()
    return _survey_payload(row, 0)


@router.get("/api/coverage-surveys")
def list_coverage_surveys(
    authorization: str | None = Header(default=None),
    status: str | None = Query(default=None, max_length=40),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    context = _reviewer_context(authorization, db)
    _require_role(context, {"coverage_reviewer", "editor"})
    query = db.query(CoverageSurvey).filter(CoverageSurvey.tenant_id == context.tenant_id)
    if status:
        query = query.filter(CoverageSurvey.status == status)
    total = query.count()
    rows = query.order_by(CoverageSurvey.created_at.desc()).limit(limit).offset(offset).all()
    items = []
    for row in rows:
        count = db.query(CoverageSurveyReview).filter(
            CoverageSurveyReview.survey_id == row.id,
            CoverageSurveyReview.tenant_id == context.tenant_id,
        ).count()
        items.append(_survey_payload(row, count))
    return {"items": items, "total": total, "limit": limit, "offset": offset}


@router.post("/api/coverage-surveys/{survey_id}/reviews")
def review_coverage_survey(
    survey_id: str,
    payload: CoverageSurveyReviewCreate,
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    context = _reviewer_context(authorization, db)
    _require_role(context, {"coverage_reviewer", "editor"})
    row = db.query(CoverageSurvey).filter(
        CoverageSurvey.id == survey_id,
        CoverageSurvey.tenant_id == context.tenant_id,
    ).first()
    if row is None:
        raise HTTPException(status_code=404, detail="coverage survey not found")
    if row.status in {"approved_gap", "not_approved"}:
        raise HTTPException(status_code=409, detail="coverage survey is already finalized")
    review = CoverageSurveyReview(
        tenant_id=context.tenant_id,
        survey_id=row.id,
        reviewer_id=context.reviewer_id,
        decision=payload.decision,
        evidence_urls_json=json.dumps([str(url) for url in payload.evidence_urls]),
        rationale=payload.rationale.strip(),
    )
    db.add(review)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="reviewer has already reviewed this survey",
        ) from exc

    approvals = db.query(CoverageSurveyReview).filter(
        CoverageSurveyReview.survey_id == row.id,
        CoverageSurveyReview.tenant_id == context.tenant_id,
        CoverageSurveyReview.decision == "approve_gap",
    ).count()
    rejections = db.query(CoverageSurveyReview).filter(
        CoverageSurveyReview.survey_id == row.id,
        CoverageSurveyReview.tenant_id == context.tenant_id,
        CoverageSurveyReview.decision == "reject_gap",
    ).count()
    if rejections:
        row.status = "not_approved"
    elif approvals >= 2:
        row.status = "approved_gap"
        row.approved_at = _now()
    elif payload.decision == "request_revision":
        row.status = "revision_requested"
    elif approvals == 1:
        row.status = "awaiting_independent_review"
    else:
        row.status = "survey_submitted"

    _audit(
        db,
        context.tenant_id,
        context.reviewer_id,
        "coverage_survey_review_recorded",
        "coverage_survey",
        row.id,
        {"decision": payload.decision, "status": row.status},
    )
    db.commit()
    return _survey_payload(row, approvals + rejections)


@router.get("/api/coverage-gaps")
def list_approved_coverage_gaps(
    state_code: str | None = Query(default=None, pattern=r"^[A-Z]{2}$"),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    query = db.query(CoverageSurvey).filter(CoverageSurvey.status == "approved_gap")
    if state_code:
        query = query.filter(CoverageSurvey.state_code == state_code)
    total = query.count()
    rows = (
        query.order_by(CoverageSurvey.state_code, CoverageSurvey.county_geoid)
        .limit(limit)
        .offset(offset)
        .all()
    )
    items = []
    for row in rows:
        count = db.query(CoverageSurveyReview).filter(
            CoverageSurveyReview.survey_id == row.id,
            CoverageSurveyReview.decision == "approve_gap",
        ).count()
        items.append(_survey_payload(row, count))
    return {"items": items, "total": total, "limit": limit, "offset": offset}



def _crisis_story_payload(
    row: CrisisStory,
    reviews: list[CrisisStoryReview] | None = None,
) -> dict[str, object]:
    payload: dict[str, object] = {
        "story_id": row.id,
        "source_url": row.source_url,
        "publisher_domain": row.publisher_domain,
        "headline": row.headline,
        "published_at_utc": row.published_at_utc,
        "region": row.region,
        "search_theme": row.search_theme,
        "query_state_codes": json.loads(row.query_state_codes_json),
        "geographic_attribution": row.geographic_attribution,
        "last_seen_at_utc": row.last_seen_at_utc,
        "query_matches": json.loads(row.query_matches_json),
        "editorial_status": row.editorial_status,
        "published_at": row.published_at.isoformat() if row.published_at else None,
    }
    if reviews is not None:
        payload["review_count"] = len(reviews)
        payload["editorial_reviews"] = [
            {
                "reviewer_id": review.reviewer_id,
                "decision": review.decision,
                "impact_dimensions": json.loads(review.impact_dimensions_json),
                "planning_horizons": json.loads(review.planning_horizons_json),
                "positive_counterweights": json.loads(review.positive_counterweights_json),
                "positive_counterweight_scan_completed": (
                    review.positive_counterweight_scan_completed
                ),
                "forgiveness_principle_acknowledged": (
                    review.forgiveness_principle_acknowledged
                ),
                "accountability_context": review.accountability_context,
                "evidence_urls": json.loads(review.evidence_urls_json),
                "rationale": review.rationale,
                "reviewed_at": review.created_at.isoformat(),
            }
            for review in reviews
        ]
    return payload


@router.post("/api/admin/crisis-watch/import")
def import_crisis_watch_stories(
    payload: CrisisStoryImportBatch,
    x_admin_token: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    _require_admin(x_admin_token)
    tenant = _public_tenant(db)
    created = 0
    updated = 0
    for item in payload.stories:
        source_url = str(item.source_url)
        row = db.query(CrisisStory).filter(CrisisStory.id == item.story_id).first()
        source_match = (
            db.query(CrisisStory)
            .filter(CrisisStory.source_url == source_url)
            .first()
        )
        if source_match is not None and source_match.id != item.story_id:
            raise HTTPException(
                status_code=409,
                detail="source URL already belongs to a different stable story ID",
            )
        if row is not None and row.source_url != source_url:
            raise HTTPException(
                status_code=409,
                detail="story ID already belongs to a different source URL",
            )
        incoming_matches = item.query_matches
        if row is None:
            row = CrisisStory(
                id=item.story_id,
                tenant_id=tenant.id,
                source_url=source_url,
                publisher_domain=item.publisher_domain.lower(),
                headline=item.headline,
                published_at_utc=item.published_at_utc,
                region=item.region,
                search_theme=item.search_theme,
                query_state_codes_json=json.dumps(item.query_state_codes),
                geographic_attribution=item.geographic_attribution,
                last_seen_at_utc=item.last_seen_at_utc,
                query_matches_json=json.dumps(incoming_matches, ensure_ascii=False),
                editorial_status="pending_editorial_review",
            )
            db.add(row)
            created += 1
        else:
            matches = json.loads(row.query_matches_json)
            for match in incoming_matches:
                if match not in matches:
                    matches.append(match)
            row.query_matches_json = json.dumps(matches, ensure_ascii=False)
            row.last_seen_at_utc = item.last_seen_at_utc
            updated += 1
    db.flush()
    _audit(
        db,
        tenant.id,
        "admin",
        "crisis_watch_articles_imported",
        "crisis_watch_batch",
        str(uuid4()),
        {"created": created, "updated": updated, "received": len(payload.stories)},
    )
    db.commit()
    return {"created": created, "updated": updated, "received": len(payload.stories)}


@router.get("/api/crisis-watch/inbox")
def list_crisis_watch_inbox(
    authorization: str | None = Header(default=None),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    context = _reviewer_context(authorization, db)
    _require_role(context, {"editor"})
    query = db.query(CrisisStory).filter(
        CrisisStory.tenant_id == context.tenant_id,
        CrisisStory.editorial_status.in_(
            [
                "pending_editorial_review",
                "awaiting_independent_review",
                "revision_requested",
            ]
        ),
    )
    total = query.count()
    rows = (
        query.order_by(CrisisStory.last_seen_at_utc.desc())
        .limit(limit)
        .offset(offset)
        .all()
    )
    items = []
    for row in rows:
        count = db.query(CrisisStoryReview).filter(
            CrisisStoryReview.story_id == row.id,
            CrisisStoryReview.tenant_id == context.tenant_id,
        ).count()
        items.append({**_crisis_story_payload(row), "review_count": count})
    return {"items": items, "total": total, "limit": limit, "offset": offset}


@router.post("/api/crisis-watch/stories/{story_id}/reviews")
def review_crisis_watch_story(
    story_id: str,
    payload: CrisisStoryReviewCreate,
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    context = _reviewer_context(authorization, db)
    _require_role(context, {"editor"})
    row = db.query(CrisisStory).filter(
        CrisisStory.id == story_id,
        CrisisStory.tenant_id == context.tenant_id,
    ).first()
    if row is None:
        raise HTTPException(status_code=404, detail="Crisis Watch story not found")
    if row.editorial_status in {"published", "rejected"}:
        raise HTTPException(status_code=409, detail="Crisis Watch story is finalized")

    review = CrisisStoryReview(
        tenant_id=context.tenant_id,
        story_id=row.id,
        reviewer_id=context.reviewer_id,
        decision=payload.decision,
        impact_dimensions_json=json.dumps(
            {
                key: value.model_dump()
                for key, value in payload.impact_dimensions.items()
            },
            ensure_ascii=False,
            sort_keys=True,
        ),
        planning_horizons_json=json.dumps(
            payload.planning_horizons,
            ensure_ascii=False,
            sort_keys=True,
        ),
        positive_counterweights_json=json.dumps(
            [
                {
                    "description": item.description,
                    "source_url": str(item.source_url),
                }
                for item in payload.positive_counterweights
            ],
            ensure_ascii=False,
        ),
        positive_counterweight_scan_completed=(
            payload.positive_counterweight_scan_completed
        ),
        forgiveness_principle_acknowledged=(
            payload.forgiveness_principle_acknowledged
        ),
        accountability_context=payload.accountability_context.strip(),
        evidence_urls_json=json.dumps(
            [str(url) for url in payload.evidence_urls],
            ensure_ascii=False,
        ),
        rationale=payload.rationale.strip(),
    )
    db.add(review)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="editor has already reviewed this Crisis Watch story",
        ) from exc

    approvals = db.query(CrisisStoryReview).filter(
        CrisisStoryReview.story_id == row.id,
        CrisisStoryReview.tenant_id == context.tenant_id,
        CrisisStoryReview.decision == "approve",
    ).count()
    rejections = db.query(CrisisStoryReview).filter(
        CrisisStoryReview.story_id == row.id,
        CrisisStoryReview.tenant_id == context.tenant_id,
        CrisisStoryReview.decision == "reject",
    ).count()
    if rejections:
        row.editorial_status = "rejected"
        row.published_at = None
    elif approvals >= 2:
        row.editorial_status = "published"
        row.published_at = _now()
    elif payload.decision == "request_revision":
        row.editorial_status = "revision_requested"
    else:
        row.editorial_status = "awaiting_independent_review"

    _audit(
        db,
        context.tenant_id,
        context.reviewer_id,
        "crisis_watch_editorial_review_recorded",
        "crisis_story",
        row.id,
        {"decision": payload.decision, "editorial_status": row.editorial_status},
    )
    db.commit()
    return {
        "story_id": row.id,
        "editorial_status": row.editorial_status,
        "review_count": approvals + rejections,
        "published_at": row.published_at.isoformat() if row.published_at else None,
    }


@router.get("/api/crisis-watch/stories")
def list_published_crisis_watch_stories(
    region: str | None = Query(default=None, max_length=24),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    query = db.query(CrisisStory).filter(
        CrisisStory.tenant_id == "public",
        CrisisStory.editorial_status == "published",
    )
    if region:
        query = query.filter(CrisisStory.region == region)
    total = query.count()
    rows = (
        query.order_by(CrisisStory.published_at.desc())
        .limit(limit)
        .offset(offset)
        .all()
    )
    items = []
    for row in rows:
        reviews = (
            db.query(CrisisStoryReview)
            .filter(
                CrisisStoryReview.story_id == row.id,
                CrisisStoryReview.tenant_id == "public",
                CrisisStoryReview.decision == "approve",
            )
            .order_by(CrisisStoryReview.created_at)
            .all()
        )
        items.append(_crisis_story_payload(row, reviews))
    return {"items": items, "total": total, "limit": limit, "offset": offset}



@router.get("/api/love-grace-mercy/registry")
def list_love_grace_mercy_registry(
    pillar: Literal["Love", "Grace", "Mercy"] | None = Query(default=None),
    state_code: str | None = Query(default=None, pattern=r"^[A-Z]{2}$"),
    geocoded_only: bool = False,
    include_legacy: bool = True,
    include_enterprise: bool = True,
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    registry_path = (
        Path(__file__).resolve().parents[3]
        / "data"
        / "registry"
        / "love-grace-mercy.json"
    )
    if not registry_path.exists():
        raise HTTPException(
            status_code=503,
            detail="legacy Love Grace Mercy registry is unavailable",
        )
    legacy_registry = json.loads(registry_path.read_text(encoding="utf-8"))
    combined: list[dict[str, object]] = []
    if include_legacy:
        for record in legacy_registry["records"]:
            if pillar and pillar not in record["pillar_candidates"]:
                continue
            if state_code and record["state"] != state_code:
                continue
            if geocoded_only and (
                record["latitude"] is None or record["longitude"] is None
            ):
                continue
            combined.append(
                {
                    **record,
                    "record_origin": "legacy_snapshot",
                    "current_enterprise_status": "pending_reverification",
                }
            )

    enterprise_query = db.query(ProviderSubmission).filter(
        ProviderSubmission.entity_type == "service_beacon",
        ProviderSubmission.status == "verified",
        ProviderSubmission.opt_in_public_listing.is_(True),
    )
    if state_code:
        enterprise_query = enterprise_query.filter(
            ProviderSubmission.state_code == state_code
        )
    if pillar:
        enterprise_query = enterprise_query.filter(
            ProviderSubmission.beacon_pillar == pillar
        )
    enterprise_rows = enterprise_query.order_by(ProviderSubmission.name).all()
    if include_enterprise:
        for row in enterprise_rows:
            if geocoded_only and (row.latitude is None or row.longitude is None):
                continue
            item = _provider_payload(row, 2)
            item.pop("tenant_id", None)
            item["record_origin"] = "enterprise_verified"
            item["current_enterprise_status"] = "verified"
            combined.append(item)
    combined.sort(
        key=lambda item: (
            str(item.get("state") or item.get("state_code") or ""),
            str(item.get("town") or ""),
            str(item.get("name") or ""),
            str(item.get("submission_id") or item.get("entity_id") or ""),
        )
    )
    total = len(combined)
    items = combined[offset : offset + limit]
    return {
        "legacy_snapshot": {
            "as_of": legacy_registry["as_of"],
            "source_record_count": legacy_registry["source_record_count"],
            "legacy_beacon_count": legacy_registry["legacy_beacon_count"],
            "legacy_directory_count": legacy_registry["legacy_directory_count"],
            "entity_count": legacy_registry["entity_count"],
            "geocoded_entity_count": legacy_registry["geocoded_entity_count"],
        },
        "enterprise_verified_count": len(enterprise_rows),
        "total": total,
        "limit": limit,
        "offset": offset,
        "items": items,
    }


@router.post("/api/admin/tenants/{tenant_id}/credentials/{credential_id}/revoke")
def revoke_tenant_credential(
    tenant_id: str,
    credential_id: str,
    x_admin_token: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    _require_admin(x_admin_token)
    credential = db.query(TenantCredential).filter(
        TenantCredential.id == credential_id,
        TenantCredential.tenant_id == tenant_id,
    ).first()
    if credential is None:
        raise HTTPException(status_code=404, detail="tenant credential not found")
    if credential.revoked_at is None:
        credential.revoked_at = _now()
        _audit(
            db,
            tenant_id,
            "admin",
            "tenant_credential_revoked",
            "tenant_credential",
            credential.id,
            {"reviewer_id": credential.reviewer_id, "role": credential.role},
        )
        db.commit()
    return {
        "credential_id": credential.id,
        "tenant_id": tenant_id,
        "reviewer_id": credential.reviewer_id,
        "role": credential.role,
        "revoked": True,
        "revoked_at": credential.revoked_at.isoformat(),
    }
