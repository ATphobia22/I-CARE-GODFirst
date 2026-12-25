"""Persist human-reviewed Crisis Watch articles and editorial scorecards.

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-25
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "crisis_stories",
        sa.Column("id", sa.String(length=24), nullable=False),
        sa.Column("tenant_id", sa.String(length=36), nullable=False),
        sa.Column("source_url", sa.String(length=512), nullable=False),
        sa.Column("publisher_domain", sa.String(length=255), nullable=False),
        sa.Column("headline", sa.String(length=1000), nullable=False),
        sa.Column("published_at_utc", sa.String(length=32), nullable=True),
        sa.Column("region", sa.String(length=24), nullable=False),
        sa.Column("search_theme", sa.String(length=32), nullable=False),
        sa.Column("query_state_codes_json", sa.Text(), nullable=False),
        sa.Column("geographic_attribution", sa.String(length=64), nullable=False),
        sa.Column("last_seen_at_utc", sa.String(length=32), nullable=False),
        sa.Column("query_matches_json", sa.Text(), nullable=False),
        sa.Column(
            "editorial_status",
            sa.String(length=40),
            nullable=False,
            server_default="pending_editorial_review",
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("source_url", name="uq_crisis_stories_source_url"),
    )
    op.create_index("ix_crisis_stories_tenant_id", "crisis_stories", ["tenant_id"])
    op.create_index("ix_crisis_stories_editorial_status", "crisis_stories", ["editorial_status"])

    op.create_table(
        "crisis_story_reviews",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("tenant_id", sa.String(length=36), nullable=False),
        sa.Column("story_id", sa.String(length=24), nullable=False),
        sa.Column("reviewer_id", sa.String(length=120), nullable=False),
        sa.Column("decision", sa.String(length=32), nullable=False),
        sa.Column("impact_dimensions_json", sa.Text(), nullable=False),
        sa.Column("planning_horizons_json", sa.Text(), nullable=False),
        sa.Column("positive_counterweights_json", sa.Text(), nullable=False),
        sa.Column("positive_counterweight_scan_completed", sa.Boolean(), nullable=False),
        sa.Column("forgiveness_principle_acknowledged", sa.Boolean(), nullable=False),
        sa.Column("accountability_context", sa.Text(), nullable=False),
        sa.Column("evidence_urls_json", sa.Text(), nullable=False),
        sa.Column("rationale", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["story_id"], ["crisis_stories.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("story_id", "reviewer_id", name="uq_crisis_story_reviewer"),
    )
    op.create_index("ix_crisis_story_reviews_tenant_id", "crisis_story_reviews", ["tenant_id"])
    op.create_index("ix_crisis_story_reviews_story_id", "crisis_story_reviews", ["story_id"])


def downgrade() -> None:
    op.drop_index("ix_crisis_story_reviews_story_id", table_name="crisis_story_reviews")
    op.drop_index("ix_crisis_story_reviews_tenant_id", table_name="crisis_story_reviews")
    op.drop_table("crisis_story_reviews")
    op.drop_index("ix_crisis_stories_editorial_status", table_name="crisis_stories")
    op.drop_index("ix_crisis_stories_tenant_id", table_name="crisis_stories")
    op.drop_table("crisis_stories")
