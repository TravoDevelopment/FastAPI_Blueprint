"""add execution inputs (coordinates, category code, radius) to scraping jobs

Revision ID: d9f1a3c5e7b2
Revises: c8e4a1f7b2d9
Create Date: 2026-12-06 00:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

from app.core.config import config

revision: str = "d9f1a3c5e7b2"
down_revision: str | Sequence[str] | None = "c8e4a1f7b2d9"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

SCHEMA = config.DB_SCHEMA


def upgrade() -> None:
    """Add discovery execution inputs to scraping_jobs and backfill from destinations/categories."""
    op.add_column("scraping_jobs", sa.Column("latitude", sa.Float(), nullable=True), schema=SCHEMA)
    op.add_column("scraping_jobs", sa.Column("longitude", sa.Float(), nullable=True), schema=SCHEMA)
    op.add_column(
        "scraping_jobs",
        sa.Column("category_code", sa.String(length=100), nullable=True),
        schema=SCHEMA,
    )
    op.add_column(
        "scraping_jobs",
        sa.Column("radius_meters", sa.Integer(), nullable=True),
        schema=SCHEMA,
    )
    op.execute(
        f"""
        UPDATE {SCHEMA}.scraping_jobs AS job
        SET
            latitude = destination.latitude,
            longitude = destination.longitude,
            category_code = category.code,
            radius_meters = 1000
        FROM {SCHEMA}.destinations AS destination, {SCHEMA}.categories AS category
        WHERE job.destination_id = destination.id
          AND category.id = job.category_id
        """
    )
    op.execute(
        f"UPDATE {SCHEMA}.scraping_jobs SET latitude = 0, longitude = 0, category_code = '', radius_meters = 1000 "
        f"WHERE latitude IS NULL OR longitude IS NULL OR category_code IS NULL OR radius_meters IS NULL"
    )
    op.alter_column("scraping_jobs", "latitude", nullable=False, schema=SCHEMA)
    op.alter_column("scraping_jobs", "longitude", nullable=False, schema=SCHEMA)
    op.alter_column("scraping_jobs", "category_code", nullable=False, schema=SCHEMA)
    op.alter_column("scraping_jobs", "radius_meters", nullable=False, schema=SCHEMA)


def downgrade() -> None:
    """Remove execution input columns."""
    op.drop_column("scraping_jobs", "radius_meters", schema=SCHEMA)
    op.drop_column("scraping_jobs", "category_code", schema=SCHEMA)
    op.drop_column("scraping_jobs", "longitude", schema=SCHEMA)
    op.drop_column("scraping_jobs", "latitude", schema=SCHEMA)
