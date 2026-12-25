"""Add tenant-scoped provider verification and approved coverage surveys.

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-25
"""

from __future__ import annotations

from datetime import datetime, timezone

import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "tenants",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("slug", sa.String(length=80), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False, server_default="active"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("slug", name="uq_tenants_slug"),
    )
    op.create_index("ix_tenants_slug", "tenants", ["slug"], unique=True)
    op.bulk_insert(
        sa.table(
            "tenants",
            sa.column("id", sa.String()),
            sa.column("name", sa.String()),
            sa.column("slug", sa.String()),
            sa.column("status", sa.String()),
            sa.column("created_at", sa.DateTime(timezone=True)),
        ),
        [
            {
                "id": "public",
                "name": "Public community submissions",
                "slug": "public",
                "status": "active",
                "created_at": datetime.now(timezone.utc),
            }
        ],
    )

    op.create_table(
        "tenant_credentials",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("tenant_id", sa.String(length=36), nullable=False),
        sa.Column("reviewer_id", sa.String(length=120), nullable=False),
        sa.Column("role", sa.String(length=32), nullable=False),
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("token_hash", name="uq_tenant_credentials_token_hash"),
    )
    op.create_index("ix_tenant_credentials_tenant_id", "tenant_credentials", ["tenant_id"])

    op.create_table(
        "provider_submissions",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("tenant_id", sa.String(length=36), nullable=False),
        sa.Column("entity_type", sa.String(length=32), nullable=False),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("category", sa.String(length=128), nullable=True),
        sa.Column("state_code", sa.String(length=2), nullable=True),
        sa.Column("county_geoid", sa.String(length=5), nullable=True),
        sa.Column("address", sa.String(length=255), nullable=True),
        sa.Column("town", sa.String(length=128), nullable=True),
        sa.Column("website", sa.String(length=512), nullable=True),
        sa.Column("phone", sa.String(length=64), nullable=True),
        sa.Column("latitude", sa.Float(), nullable=True),
        sa.Column("longitude", sa.Float(), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("source_urls_json", sa.Text(), nullable=False),
        sa.Column("public_facility", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("opt_in_public_listing", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("contact_email", sa.String(length=254), nullable=True),
        sa.Column("status", sa.String(length=40), nullable=False, server_default="pending_review"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_provider_submissions_tenant_id", "provider_submissions", ["tenant_id"])
    op.create_index("ix_provider_submissions_state_code", "provider_submissions", ["state_code"])
    op.create_index(
        "ix_provider_submissions_county_geoid", "provider_submissions", ["county_geoid"]
    )
    op.create_index("ix_provider_submissions_status", "provider_submissions", ["status"])

    op.create_table(
        "provider_reviews",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("tenant_id", sa.String(length=36), nullable=False),
        sa.Column("submission_id", sa.String(length=36), nullable=False),
        sa.Column("reviewer_id", sa.String(length=120), nullable=False),
        sa.Column("decision", sa.String(length=32), nullable=False),
        sa.Column("evidence_urls_json", sa.Text(), nullable=False),
        sa.Column("rationale", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["submission_id"], ["provider_submissions.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("submission_id", "reviewer_id", name="uq_provider_reviewer"),
    )
    op.create_index("ix_provider_reviews_tenant_id", "provider_reviews", ["tenant_id"])
    op.create_index("ix_provider_reviews_submission_id", "provider_reviews", ["submission_id"])

    op.create_table(
        "coverage_surveys",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("tenant_id", sa.String(length=36), nullable=False),
        sa.Column("state_code", sa.String(length=2), nullable=False),
        sa.Column("county_geoid", sa.String(length=5), nullable=False),
        sa.Column("topic", sa.String(length=160), nullable=False),
        sa.Column("scope", sa.Text(), nullable=False),
        sa.Column("methodology", sa.Text(), nullable=False),
        sa.Column("search_radius_miles", sa.Float(), nullable=False),
        sa.Column("source_urls_json", sa.Text(), nullable=False),
        sa.Column("limitations", sa.Text(), nullable=False),
        sa.Column("survey_period_start", sa.String(length=10), nullable=False),
        sa.Column("survey_period_end", sa.String(length=10), nullable=False),
        sa.Column(
            "status", sa.String(length=40), nullable=False, server_default="survey_submitted"
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_coverage_surveys_tenant_id", "coverage_surveys", ["tenant_id"])
    op.create_index("ix_coverage_surveys_state_code", "coverage_surveys", ["state_code"])
    op.create_index("ix_coverage_surveys_county_geoid", "coverage_surveys", ["county_geoid"])
    op.create_index("ix_coverage_surveys_status", "coverage_surveys", ["status"])

    op.create_table(
        "coverage_survey_reviews",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("tenant_id", sa.String(length=36), nullable=False),
        sa.Column("survey_id", sa.String(length=36), nullable=False),
        sa.Column("reviewer_id", sa.String(length=120), nullable=False),
        sa.Column("decision", sa.String(length=32), nullable=False),
        sa.Column("evidence_urls_json", sa.Text(), nullable=False),
        sa.Column("rationale", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["survey_id"], ["coverage_surveys.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("survey_id", "reviewer_id", name="uq_coverage_reviewer"),
    )
    op.create_index(
        "ix_coverage_survey_reviews_tenant_id", "coverage_survey_reviews", ["tenant_id"]
    )
    op.create_index(
        "ix_coverage_survey_reviews_survey_id", "coverage_survey_reviews", ["survey_id"]
    )

    op.create_table(
        "audit_events",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("tenant_id", sa.String(length=36), nullable=True),
        sa.Column("actor_id", sa.String(length=120), nullable=False),
        sa.Column("action", sa.String(length=80), nullable=False),
        sa.Column("object_type", sa.String(length=80), nullable=False),
        sa.Column("object_id", sa.String(length=36), nullable=False),
        sa.Column("details_json", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_audit_events_tenant_id", "audit_events", ["tenant_id"])


def downgrade() -> None:
    op.drop_index("ix_audit_events_tenant_id", table_name="audit_events")
    op.drop_table("audit_events")
    op.drop_index("ix_coverage_survey_reviews_survey_id", table_name="coverage_survey_reviews")
    op.drop_index("ix_coverage_survey_reviews_tenant_id", table_name="coverage_survey_reviews")
    op.drop_table("coverage_survey_reviews")
    op.drop_index("ix_coverage_surveys_status", table_name="coverage_surveys")
    op.drop_index("ix_coverage_surveys_county_geoid", table_name="coverage_surveys")
    op.drop_index("ix_coverage_surveys_state_code", table_name="coverage_surveys")
    op.drop_index("ix_coverage_surveys_tenant_id", table_name="coverage_surveys")
    op.drop_table("coverage_surveys")
    op.drop_index("ix_provider_reviews_submission_id", table_name="provider_reviews")
    op.drop_index("ix_provider_reviews_tenant_id", table_name="provider_reviews")
    op.drop_table("provider_reviews")
    op.drop_index("ix_provider_submissions_status", table_name="provider_submissions")
    op.drop_index("ix_provider_submissions_county_geoid", table_name="provider_submissions")
    op.drop_index("ix_provider_submissions_state_code", table_name="provider_submissions")
    op.drop_index("ix_provider_submissions_tenant_id", table_name="provider_submissions")
    op.drop_table("provider_submissions")
    op.drop_index("ix_tenant_credentials_tenant_id", table_name="tenant_credentials")
    op.drop_table("tenant_credentials")
    op.drop_index("ix_tenants_slug", table_name="tenants")
    op.drop_table("tenants")
