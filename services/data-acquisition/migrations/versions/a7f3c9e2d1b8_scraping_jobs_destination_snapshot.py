"""scraping jobs store destination snapshot instead of source url

Revision ID: a7f3c9e2d1b8
Revises: 4e8d52bf704c
Create Date: 2026-12-06 00:00:00.000000

"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

from app.core.config import config

revision: str = "a7f3c9e2d1b8"
down_revision: str | Sequence[str] | None = "4e8d52bf704c"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

SCHEMA = config.DB_SCHEMA


def upgrade() -> None:
    """Replace source_id/source_url with destination snapshot columns."""
    op.drop_index("ix_scraping_jobs_source_id", table_name="scraping_jobs", schema=SCHEMA)
    op.drop_column("scraping_jobs", "source_url", schema=SCHEMA)
    op.alter_column("scraping_jobs", "source_id", new_column_name="destination_id", schema=SCHEMA)
    op.add_column("scraping_jobs", sa.Column("place_name", sa.String(length=160), nullable=True), schema=SCHEMA)
    op.add_column("scraping_jobs", sa.Column("facility_category_name", sa.String(length=160), nullable=True), schema=SCHEMA)
    # Backfill any pre-existing rows so the NOT NULL constraint can be applied.
    op.execute(f"UPDATE {SCHEMA}.scraping_jobs SET place_name = '' WHERE place_name IS NULL")
    op.execute(f"UPDATE {SCHEMA}.scraping_jobs SET facility_category_name = '' WHERE facility_category_name IS NULL")
    op.alter_column("scraping_jobs", "place_name", nullable=False, schema=SCHEMA)
    op.alter_column("scraping_jobs", "facility_category_name", nullable=False, schema=SCHEMA)
    op.create_index("ix_scraping_jobs_destination_id", "scraping_jobs", ["destination_id"], unique=False, schema=SCHEMA)


def downgrade() -> None:
    """Restore source_id/source_url columns."""
    op.drop_index("ix_scraping_jobs_destination_id", table_name="scraping_jobs", schema=SCHEMA)
    op.drop_column("scraping_jobs", "facility_category_name", schema=SCHEMA)
    op.drop_column("scraping_jobs", "place_name", schema=SCHEMA)
    op.alter_column("scraping_jobs", "destination_id", new_column_name="source_id", schema=SCHEMA)
    op.add_column("scraping_jobs", sa.Column("source_url", sa.Text(), nullable=True), schema=SCHEMA)
    # Backfill pre-existing rows so the NOT NULL constraint can be applied.
    op.execute(f"UPDATE {SCHEMA}.scraping_jobs SET source_url = '' WHERE source_url IS NULL")
    op.alter_column("scraping_jobs", "source_url", nullable=False, schema=SCHEMA)
    op.create_index("ix_scraping_jobs_source_id", "scraping_jobs", ["source_id"], unique=False, schema=SCHEMA)
