"""Add business jurisdiction and Lighthouse assessment provenance.

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-25
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("businesses", sa.Column("state", sa.String(length=8), nullable=True))
    op.add_column(
        "businesses",
        sa.Column("assessment_as_of", sa.String(length=32), nullable=True),
    )
    op.add_column(
        "businesses",
        sa.Column(
            "verification_status",
            sa.String(length=64),
            nullable=False,
            server_default="historical_snapshot_unverified",
        ),
    )


def downgrade() -> None:
    op.drop_column("businesses", "verification_status")
    op.drop_column("businesses", "assessment_as_of")
    op.drop_column("businesses", "state")
