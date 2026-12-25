"""Tenant-scoped provider verification and evidence-approved coverage surveys."""

from __future__ import annotations

import hashlib
import json
import secrets
from datetime import date, datetime, timezone
from typing import Literal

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
