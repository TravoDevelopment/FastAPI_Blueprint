"""add gn_identifiers to scraping schedules and parent executions

Revision ID: e1a2b3c4d5e6
Revises: d9f1a3c5e7b2
Create Date: 2026-12-08 00:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

from app.core.config import config

revision: str = "e1a2b3c4d5e6"
down_revision: str | Sequence[str] | None = "d9f1a3c5e7b2"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

SCHEMA = config.DB_SCHEMA


def upgrade() -> None:
    """Add gn_identifiers JSONB array to scraping_schedules and parent_executions."""
    op.add_column(
        "scraping_schedules",
        sa.Column(
            "gn_identifiers",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        schema=SCHEMA,
    )
    op.add_column(
        "parent_executions",
        sa.Column(
            "gn_identifiers",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        schema=SCHEMA,
    )


def downgrade() -> None:
    """Remove gn_identifiers columns."""
    op.drop_column("parent_executions", "gn_identifiers", schema=SCHEMA)
    op.drop_column("scraping_schedules", "gn_identifiers", schema=SCHEMA)
