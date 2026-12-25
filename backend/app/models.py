"""SQLAlchemy models for the iCARE datasets."""

from __future__ import annotations

from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from .db import Base


class Beacon(Base):
    __tablename__ = "beacons"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    category: Mapped[str | None] = mapped_column(String(128))
    address: Mapped[str | None] = mapped_column(String(255))
    town: Mapped[str | None] = mapped_column(String(128))
    state: Mapped[str | None] = mapped_column(String(8))
    zip: Mapped[str | None] = mapped_column(String(16))
    county: Mapped[str | None] = mapped_column(String(128))
    lat: Mapped[float | None] = mapped_column(Float)
    lng: Mapped[float | None] = mapped_column(Float)
    phone: Mapped[str | None] = mapped_column(String(64))
    website: Mapped[str | None] = mapped_column(String(512))
    description: Mapped[str | None] = mapped_column(Text)
    verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    as_of: Mapped[str | None] = mapped_column(String(32))


class Directory(Base):
    __tablename__ = "directories"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    category: Mapped[str | None] = mapped_column(String(128))
    subcategory: Mapped[str | None] = mapped_column(String(128))
    county: Mapped[str | None] = mapped_column(String(128))
    state: Mapped[str | None] = mapped_column(String(8))
    town: Mapped[str | None] = mapped_column(String(128))
    address: Mapped[str | None] = mapped_column(String(255))
    phone: Mapped[str | None] = mapped_column(String(64))
    website: Mapped[str | None] = mapped_column(String(512))
    source_name: Mapped[str | None] = mapped_column(String(255))
    source_url: Mapped[str | None] = mapped_column(String(512))
    status: Mapped[str | None] = mapped_column(String(64))
    verified_on: Mapped[str | None] = mapped_column(String(32))
    in_icare_already: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    notes: Mapped[str | None] = mapped_column(Text)


class Town(Base):
    __tablename__ = "towns"

    name: Mapped[str] = mapped_column(String(128), primary_key=True)
    state: Mapped[str] = mapped_column(String(8), primary_key=True)
    county: Mapped[str | None] = mapped_column(String(128))
    nearest_beacon_miles: Mapped[float | None] = mapped_column(Float)
    within10: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


class County(Base):
    __tablename__ = "counties"

    county: Mapped[str] = mapped_column(String(128), primary_key=True)
    state: Mapped[str] = mapped_column(String(8), primary_key=True)
    seat: Mapped[str | None] = mapped_column(String(128))
    url: Mapped[str | None] = mapped_column(String(512))
    hazard: Mapped[str | None] = mapped_column(String(128))
    doing_json: Mapped[str | None] = mapped_column(Text)  # JSON-encoded list/dict
    needs_json: Mapped[str | None] = mapped_column(Text)  # JSON-encoded list/dict


class Grant(Base):
    __tablename__ = "grants"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    agency: Mapped[str | None] = mapped_column(String(255))
    jurisdiction: Mapped[str | None] = mapped_column(String(128))
    category: Mapped[str | None] = mapped_column(String(128))
    who: Mapped[str | None] = mapped_column(String(255))
    detail: Mapped[str | None] = mapped_column(Text)
    url: Mapped[str | None] = mapped_column(String(512))


class Business(Base):
    __tablename__ = "businesses"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    kind: Mapped[str | None] = mapped_column(String(128))
    orientation: Mapped[str | None] = mapped_column(String(128))
    town: Mapped[str | None] = mapped_column(String(128))
    state: Mapped[str | None] = mapped_column(String(8))
    offers: Mapped[str | None] = mapped_column(Text)
    # JSON-encoded five-dimension scorecard plus separate lighthouse_score.
    dims_json: Mapped[str | None] = mapped_column(Text)
    lighthouse: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    avg: Mapped[float | None] = mapped_column(Float)
    verdict: Mapped[str | None] = mapped_column(String(255))
    assessment_as_of: Mapped[str | None] = mapped_column(String(32))
    verification_status: Mapped[str] = mapped_column(
        String(64), default="historical_snapshot_unverified", nullable=False
    )


class Case(Base):
    __tablename__ = "cases"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    period: Mapped[str | None] = mapped_column(String(128))
    gi_score: Mapped[float | None] = mapped_column(Float)
    risk: Mapped[str | None] = mapped_column(String(128))
    anchor: Mapped[str | None] = mapped_column(String(255))
    diagnosis: Mapped[str | None] = mapped_column(Text)


class Proposal(Base):
    __tablename__ = "proposals"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    town: Mapped[str | None] = mapped_column(String(128))
    county: Mapped[str | None] = mapped_column(String(128))
    concept: Mapped[str | None] = mapped_column(String(255))
    model: Mapped[str | None] = mapped_column(String(255))
    why: Mapped[str | None] = mapped_column(Text)



class Tenant(Base):
    """Organization boundary for submissions, reviews, and survey evidence."""

    __tablename__ = "tenants"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    slug: Mapped[str] = mapped_column(String(80), nullable=False, unique=True, index=True)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="active")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc)
    )


class TenantCredential(Base):
    """Hashed, revocable reviewer or submitter credential scoped to one tenant."""

    __tablename__ = "tenant_credentials"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    tenant_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True
    )
    reviewer_id: Mapped[str] = mapped_column(String(120), nullable=False)
    role: Mapped[str] = mapped_column(String(32), nullable=False)
    token_hash: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc)
    )
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class ProviderSubmission(Base):
    """Resident or tenant-submitted organization candidate; never verified on creation."""

    __tablename__ = "provider_submissions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    tenant_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True
    )
    entity_type: Mapped[str] = mapped_column(String(32), nullable=False)
    beacon_pillar: Mapped[str | None] = mapped_column(String(16))
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    category: Mapped[str | None] = mapped_column(String(128))
    state_code: Mapped[str | None] = mapped_column(String(2), index=True)
    county_geoid: Mapped[str | None] = mapped_column(String(5), index=True)
    address: Mapped[str | None] = mapped_column(String(255))
    town: Mapped[str | None] = mapped_column(String(128))
    website: Mapped[str | None] = mapped_column(String(512))
    phone: Mapped[str | None] = mapped_column(String(64))
    latitude: Mapped[float | None] = mapped_column(Float)
    longitude: Mapped[float | None] = mapped_column(Float)
    description: Mapped[str | None] = mapped_column(Text)
    source_urls_json: Mapped[str] = mapped_column(Text, nullable=False, default="[]")
    public_facility: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    opt_in_public_listing: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    opt_in_evidence_url: Mapped[str | None] = mapped_column(String(512))
    contact_email: Mapped[str | None] = mapped_column(String(254))
    status: Mapped[str] = mapped_column(
        String(40), nullable=False, default="pending_review", index=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc)
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc)
    )
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class ProviderReview(Base):
    """Append-only independent review; one reviewer can review a submission once."""

    __tablename__ = "provider_reviews"
    __table_args__ = (
        UniqueConstraint("submission_id", "reviewer_id", name="uq_provider_reviewer"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    tenant_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True
    )
    submission_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("provider_submissions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    reviewer_id: Mapped[str] = mapped_column(String(120), nullable=False)
    decision: Mapped[str] = mapped_column(String(32), nullable=False)
    evidence_urls_json: Mapped[str] = mapped_column(Text, nullable=False)
    rationale: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc)
    )


class CoverageSurvey(Base):
    """Evidence-bounded survey; never becomes a service gap from absence alone."""

    __tablename__ = "coverage_surveys"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    tenant_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True
    )
    state_code: Mapped[str] = mapped_column(String(2), nullable=False, index=True)
    county_geoid: Mapped[str] = mapped_column(String(5), nullable=False, index=True)
    topic: Mapped[str] = mapped_column(String(160), nullable=False)
    scope: Mapped[str] = mapped_column(Text, nullable=False)
    methodology: Mapped[str] = mapped_column(Text, nullable=False)
    search_radius_miles: Mapped[float] = mapped_column(Float, nullable=False)
    source_urls_json: Mapped[str] = mapped_column(Text, nullable=False)
    limitations: Mapped[str] = mapped_column(Text, nullable=False)
    survey_period_start: Mapped[str] = mapped_column(String(10), nullable=False)
    survey_period_end: Mapped[str] = mapped_column(String(10), nullable=False)
    status: Mapped[str] = mapped_column(
        String(40), nullable=False, default="survey_submitted", index=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc)
    )
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class CoverageSurveyReview(Base):
    """Two-person independent approval gate for any published coverage-gap finding."""

    __tablename__ = "coverage_survey_reviews"
    __table_args__ = (UniqueConstraint("survey_id", "reviewer_id", name="uq_coverage_reviewer"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    tenant_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True
    )
    survey_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("coverage_surveys.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    reviewer_id: Mapped[str] = mapped_column(String(120), nullable=False)
    decision: Mapped[str] = mapped_column(String(32), nullable=False)
    evidence_urls_json: Mapped[str] = mapped_column(Text, nullable=False)
    rationale: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc)
    )


class AuditEvent(Base):
    """Append-only audit history for tenant, provider, and survey workflow actions."""

    __tablename__ = "audit_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    tenant_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("tenants.id"), index=True)
    actor_id: Mapped[str] = mapped_column(String(120), nullable=False)
    action: Mapped[str] = mapped_column(String(80), nullable=False)
    object_type: Mapped[str] = mapped_column(String(80), nullable=False)
    object_id: Mapped[str] = mapped_column(String(36), nullable=False)
    details_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc)
    )



class CrisisStory(Base):
    """A discovered news article awaiting human Crisis Watch review."""

    __tablename__ = "crisis_stories"

    id: Mapped[str] = mapped_column(String(24), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True
    )
    source_url: Mapped[str] = mapped_column(String(512), nullable=False, unique=True)
    publisher_domain: Mapped[str] = mapped_column(String(255), nullable=False)
    headline: Mapped[str] = mapped_column(String(1000), nullable=False)
    published_at_utc: Mapped[str | None] = mapped_column(String(32))
    region: Mapped[str] = mapped_column(String(24), nullable=False)
    search_theme: Mapped[str] = mapped_column(String(32), nullable=False)
    query_state_codes_json: Mapped[str] = mapped_column(Text, nullable=False)
    geographic_attribution: Mapped[str] = mapped_column(String(64), nullable=False)
    last_seen_at_utc: Mapped[str] = mapped_column(String(32), nullable=False)
    query_matches_json: Mapped[str] = mapped_column(Text, nullable=False)
    editorial_status: Mapped[str] = mapped_column(
        String(40), nullable=False, default="pending_editorial_review", index=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc)
    )
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class CrisisStoryReview(Base):
    """Append-only qualitative five-dimension and three-horizon editorial assessment."""

    __tablename__ = "crisis_story_reviews"
    __table_args__ = (
        UniqueConstraint("story_id", "reviewer_id", name="uq_crisis_story_reviewer"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    tenant_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("tenants.id", ondelete="CASCADE"), nullable=False, index=True
    )
    story_id: Mapped[str] = mapped_column(
        String(24), ForeignKey("crisis_stories.id", ondelete="CASCADE"), nullable=False, index=True
    )
    reviewer_id: Mapped[str] = mapped_column(String(120), nullable=False)
    decision: Mapped[str] = mapped_column(String(32), nullable=False)
    impact_dimensions_json: Mapped[str] = mapped_column(Text, nullable=False)
    planning_horizons_json: Mapped[str] = mapped_column(Text, nullable=False)
    positive_counterweights_json: Mapped[str] = mapped_column(Text, nullable=False)
    positive_counterweight_scan_completed: Mapped[bool] = mapped_column(Boolean, nullable=False)
    forgiveness_principle_acknowledged: Mapped[bool] = mapped_column(Boolean, nullable=False)
    accountability_context: Mapped[str] = mapped_column(Text, nullable=False)
    evidence_urls_json: Mapped[str] = mapped_column(Text, nullable=False)
    rationale: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc)
    )
