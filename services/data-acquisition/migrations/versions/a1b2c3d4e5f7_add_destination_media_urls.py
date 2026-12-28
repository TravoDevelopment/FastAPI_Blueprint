"""add youtube_urls and image_urls to destinations

Revision ID: a1b2c3d4e5f7
Revises: f2b3c4d5e6a7
Create Date: 2026-12-11 01:10:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

from app.core.config import config

revision: str = "a1b2c3d4e5f7"
down_revision: str | Sequence[str] | None = "f2b3c4d5e6a7"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

SCHEMA = config.DB_SCHEMA


def upgrade() -> None:
    """Add youtube_urls and image_urls JSONB arrays to destinations."""
    op.add_column(
        "destinations",
        sa.Column(
            "youtube_urls",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        schema=SCHEMA,
    )
    op.add_column(
        "destinations",
        sa.Column(
            "image_urls",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        schema=SCHEMA,
    )


def downgrade() -> None:
    """Remove youtube_urls and image_urls from destinations."""
    op.drop_column("destinations", "image_urls", schema=SCHEMA)
    op.drop_column("destinations", "youtube_urls", schema=SCHEMA)
