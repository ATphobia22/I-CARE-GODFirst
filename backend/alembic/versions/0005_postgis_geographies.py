"""Provision PostGIS geography indexes for service and provider proximity queries.

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-25
"""

from __future__ import annotations

from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        return

    op.execute("CREATE EXTENSION IF NOT EXISTS postgis")
    op.execute(
        """
        CREATE TABLE provider_geographies (
            submission_id VARCHAR(36) PRIMARY KEY
                REFERENCES provider_submissions(id) ON DELETE CASCADE,
            location geography(Point, 4326) NOT NULL,
            updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
        )
        """
    )
    op.execute(
        """
        CREATE INDEX ix_provider_geographies_location
        ON provider_geographies USING GIST (location)
        """
    )
    op.execute(
        """
        INSERT INTO provider_geographies (submission_id, location)
        SELECT id, ST_SetSRID(ST_MakePoint(longitude, latitude), 4326)::geography
        FROM provider_submissions
        WHERE latitude IS NOT NULL AND longitude IS NOT NULL
        ON CONFLICT (submission_id) DO UPDATE
        SET location = EXCLUDED.location, updated_at = now()
        """
    )
    op.execute(
        """
        CREATE TABLE beacon_geographies (
            beacon_id INTEGER PRIMARY KEY
                REFERENCES beacons(id) ON DELETE CASCADE,
            location geography(Point, 4326) NOT NULL,
            updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
        )
        """
    )
    op.execute(
        """
        CREATE INDEX ix_beacon_geographies_location
        ON beacon_geographies USING GIST (location)
        """
    )
    op.execute(
        """
        INSERT INTO beacon_geographies (beacon_id, location)
        SELECT id, ST_SetSRID(ST_MakePoint(lng, lat), 4326)::geography
        FROM beacons
        WHERE lat IS NOT NULL AND lng IS NOT NULL
        ON CONFLICT (beacon_id) DO UPDATE
        SET location = EXCLUDED.location, updated_at = now()
        """
    )


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        return
    op.execute("DROP TABLE IF EXISTS beacon_geographies")
    op.execute("DROP TABLE IF EXISTS provider_geographies")
