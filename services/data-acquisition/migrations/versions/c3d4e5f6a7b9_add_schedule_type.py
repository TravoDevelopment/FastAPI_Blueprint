"""add schedule_type to scraping_schedules and parent_executions

Revision ID: c3d4e5f6a7b9
Revises: b2c3d4e5f6a8
Create Date: 2026-12-11 13:25:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

from app.core.config import config

revision: str = "c3d4e5f6a7b9"
down_revision: str | Sequence[str] | None = "b2c3d4e5f6a8"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

SCHEMA = config.DB_SCHEMA


def upgrade() -> None:
    """Add schedule_type ('facility' | 'place') to scraping_schedules and parent_executions."""
    op.add_column(
        "scraping_schedules",
        sa.Column("schedule_type", sa.String(length=24), nullable=False, server_default=sa.text("'facility'")),
        schema=SCHEMA,
    )
    op.add_column(
        "parent_executions",
        sa.Column("schedule_type", sa.String(length=24), nullable=False, server_default=sa.text("'facility'")),
        schema=SCHEMA,
    )


def downgrade() -> None:
    """Remove schedule_type from scraping_schedules and parent_executions."""
    op.drop_column("parent_executions", "schedule_type", schema=SCHEMA)
    op.drop_column("scraping_schedules", "schedule_type", schema=SCHEMA)
