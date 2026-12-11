"""add gn_divisions table for grouped Sri Lanka GN divisions

Revision ID: b2c3d4e5f6a8
Revises: a1b2c3d4e5f7
Create Date: 2026-12-11 11:40:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

from app.core.config import config

revision: str = "b2c3d4e5f6a8"
down_revision: str | Sequence[str] | None = "a1b2c3d4e5f7"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

SCHEMA = config.DB_SCHEMA


def upgrade() -> None:
    """Create gn_divisions table."""
    op.create_table(
        "gn_divisions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("gn_identifier", sa.String(length=100), nullable=False),
        sa.Column("gnd_code", sa.String(length=100), nullable=False, server_default=""),
        sa.Column("new_gnd_code", sa.String(length=100), nullable=False, server_default=""),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("dsd", sa.String(length=160), nullable=False, server_default=""),
        sa.Column("district", sa.String(length=160), nullable=False, server_default=""),
        sa.Column("group_index", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("group_name", sa.String(length=120), nullable=False, server_default=""),
        sa.Column("geojson_geometry", sa.Text(), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.UniqueConstraint("gn_identifier", name="uq_gn_divisions_gn_identifier"),
        schema=SCHEMA,
    )
    op.create_index("ix_gn_divisions_gn_identifier", "gn_divisions", ["gn_identifier"], unique=True, schema=SCHEMA)
    op.create_index("ix_gn_divisions_name", "gn_divisions", ["name"], unique=False, schema=SCHEMA)
    op.create_index("ix_gn_divisions_district", "gn_divisions", ["district"], unique=False, schema=SCHEMA)
    op.create_index("ix_gn_divisions_group_index", "gn_divisions", ["group_index"], unique=False, schema=SCHEMA)


def downgrade() -> None:
    """Drop gn_divisions table."""
    op.drop_index("ix_gn_divisions_group_index", table_name="gn_divisions", schema=SCHEMA)
    op.drop_index("ix_gn_divisions_district", table_name="gn_divisions", schema=SCHEMA)
    op.drop_index("ix_gn_divisions_name", table_name="gn_divisions", schema=SCHEMA)
    op.drop_index("ix_gn_divisions_gn_identifier", table_name="gn_divisions", schema=SCHEMA)
    op.drop_table("gn_divisions", schema=SCHEMA)
