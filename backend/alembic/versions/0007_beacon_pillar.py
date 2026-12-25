"""Add the Love, Grace, Mercy pillar to service-beacon submissions.

Revision ID: 0007
Revises: 0006
Create Date: 2026-12-25
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "provider_submissions",
        sa.Column("beacon_pillar", sa.String(length=16), nullable=True),
    )
    op.create_index(
        "ix_provider_submissions_beacon_pillar",
        "provider_submissions",
        ["beacon_pillar"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_provider_submissions_beacon_pillar",
        table_name="provider_submissions",
    )
    op.drop_column("provider_submissions", "beacon_pillar")
