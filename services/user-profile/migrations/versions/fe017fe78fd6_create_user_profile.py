"""create user_profile

Revision ID: fe017fe78fd6
Revises:
Create Date: 2026-12-25 09:35:04.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

from app.core.config import config

# revision identifiers, used by Alembic.
revision: str = "fe017fe78fd6"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

SCHEMA = config.DB_SCHEMA


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "user_profiles",
        sa.Column("identity_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("first_name", sa.String(length=100), nullable=True),
        sa.Column("last_name", sa.String(length=100), nullable=True),
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("created_at", postgresql.TIMESTAMP(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", postgresql.TIMESTAMP(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_user_profiles")),
        schema=SCHEMA,
    )
    op.create_index(
        op.f("ix_user_profiles_identity_user_id"),
        "user_profiles",
        ["identity_user_id"],
        unique=True,
        schema=SCHEMA,
    )

    op.create_table(
        "user_preferences",
        sa.Column("profile_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("preferred_transportation", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("preferred_accommodation", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("created_at", postgresql.TIMESTAMP(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", postgresql.TIMESTAMP(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["profile_id"],
            [f"{SCHEMA}.user_profiles.id"],
            name=op.f("fk_user_preferences_profile_id_user_profiles"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_user_preferences")),
        schema=SCHEMA,
    )
    op.create_index(
        op.f("ix_user_preferences_profile_id"),
        "user_preferences",
        ["profile_id"],
        unique=True,
        schema=SCHEMA,
    )

    op.create_table(
        "preferred_features",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("preferences_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("subcategory_ref", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("created_at", postgresql.TIMESTAMP(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(
            ["preferences_id"],
            [f"{SCHEMA}.user_preferences.id"],
            name=op.f("fk_preferred_features_preferences_id_user_preferences"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_preferred_features")),
        sa.UniqueConstraint("preferences_id", "subcategory_ref", name="uq_preferred_features_preferences_subcategory"),
        schema=SCHEMA,
    )
    op.create_index(
        op.f("ix_preferred_features_preferences_id"),
        "preferred_features",
        ["preferences_id"],
        unique=False,
        schema=SCHEMA,
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(op.f("ix_preferred_features_preferences_id"), table_name="preferred_features", schema=SCHEMA)
    op.drop_table("preferred_features", schema=SCHEMA)
    op.drop_index(op.f("ix_user_preferences_profile_id"), table_name="user_preferences", schema=SCHEMA)
    op.drop_table("user_preferences", schema=SCHEMA)
    op.drop_index(op.f("ix_user_profiles_identity_user_id"), table_name="user_profiles", schema=SCHEMA)
    op.drop_table("user_profiles", schema=SCHEMA)
