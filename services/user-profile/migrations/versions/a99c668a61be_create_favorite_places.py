"""create favorite_places

Revision ID: a99c668a61be
Revises: fe017fe78fd6
Create Date: 2026-12-25 09:35:04.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

from app.core.config import config

# revision identifiers, used by Alembic.
revision: str = "a99c668a61be"
down_revision: str | Sequence[str] | None = "fe017fe78fd6"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

SCHEMA = config.DB_SCHEMA


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "favorite_places",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("profile_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("place_type", sa.String(length=32), nullable=False),
        sa.Column("place_ref", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("created_at", postgresql.TIMESTAMP(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_favorite_places")),
        sa.UniqueConstraint("profile_id", "place_type", "place_ref", name="uq_favorite_places_profile_place"),
        schema=SCHEMA,
    )
    op.create_index(
        op.f("ix_favorite_places_profile_id"),
        "favorite_places",
        ["profile_id"],
        unique=False,
        schema=SCHEMA,
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(op.f("ix_favorite_places_profile_id"), table_name="favorite_places", schema=SCHEMA)
    op.drop_table("favorite_places", schema=SCHEMA)
