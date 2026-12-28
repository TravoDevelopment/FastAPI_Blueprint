"""add discovery sequence to scraping jobs for sequential execution

Revision ID: c8e4a1f7b2d9
Revises: a7f3c9e2d1b8
Create Date: 2026-12-06 00:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

from app.core.config import config

revision: str = "c8e4a1f7b2d9"
down_revision: str | Sequence[str] | None = "a7f3c9e2d1b8"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

SCHEMA = config.DB_SCHEMA


def upgrade() -> None:
    """Add the parent-local discovery sequence and backfill existing jobs deterministically."""
    op.add_column(
        "scraping_jobs",
        sa.Column("sequence", sa.Integer(), nullable=True),
        schema=SCHEMA,
    )
    op.execute(
        f"""
        UPDATE {SCHEMA}.scraping_jobs AS job
        SET sequence = ranked.sequence_position
        FROM (
            SELECT
                id,
                ROW_NUMBER() OVER (
                    PARTITION BY parent_execution_id
                    ORDER BY created_at, id
                ) AS sequence_position
            FROM {SCHEMA}.scraping_jobs
        ) AS ranked
        WHERE job.id = ranked.id
        """
    )
    op.alter_column("scraping_jobs", "sequence", nullable=False, schema=SCHEMA)
    op.create_check_constraint(
        "positive_sequence",
        "scraping_jobs",
        "sequence >= 1",
        schema=SCHEMA,
    )
    op.create_unique_constraint(
        "uq_scraping_jobs_parent_sequence",
        "scraping_jobs",
        ["parent_execution_id", "sequence"],
        schema=SCHEMA,
    )


def downgrade() -> None:
    """Remove the parent-local discovery sequence."""
    op.drop_constraint("uq_scraping_jobs_parent_sequence", "scraping_jobs", schema=SCHEMA)
    op.drop_constraint("positive_sequence", "scraping_jobs", schema=SCHEMA)
    op.drop_column("scraping_jobs", "sequence", schema=SCHEMA)
