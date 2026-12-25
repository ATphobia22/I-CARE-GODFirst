"""Require explicit evidence for public-facility listing consent.

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-25
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "provider_submissions",
        sa.Column("opt_in_evidence_url", sa.String(length=512), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("provider_submissions", "opt_in_evidence_url")
