"""add parent_category_id to categories

Revision ID: d7f3a9c1e2b5
Revises: c5e9f2b3a1d4
Create Date: 2026-12-26 08:05:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

from app.core.config import config

# revision identifiers, used by Alembic.
revision: str = "d7f3a9c1e2b5"
down_revision: str | Sequence[str] | None = "c5e9f2b3a1d4"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

SCHEMA = config.DB_SCHEMA


def upgrade() -> None:
    """Add nullable self-referencing parent_category_id column, FK, and index to categories."""
    op.add_column(
        "categories",
        sa.Column("parent_category_id", postgresql.UUID(as_uuid=True), nullable=True),
        schema=SCHEMA,
    )
    op.create_foreign_key(
        "fk_categories_parent_category_id",
        "categories",
        "categories",
        ["parent_category_id"],
        ["id"],
        source_schema=SCHEMA,
        referent_schema=SCHEMA,
        ondelete="RESTRICT",
    )
    op.create_index(
        op.f("ix_categories_parent_category_id"),
        "categories",
        ["parent_category_id"],
        unique=False,
        schema=SCHEMA,
    )


def downgrade() -> None:
    """Remove parent_category_id index, foreign key, and column from categories."""
    op.drop_index(op.f("ix_categories_parent_category_id"), table_name="categories", schema=SCHEMA)
    op.drop_constraint("fk_categories_parent_category_id", "categories", schema=SCHEMA, type_="foreignkey")
    op.drop_column("categories", "parent_category_id", schema=SCHEMA)
