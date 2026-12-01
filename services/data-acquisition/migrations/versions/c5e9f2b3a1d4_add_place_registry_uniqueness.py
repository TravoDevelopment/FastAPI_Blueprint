"""add place registry uniqueness constraints

Revision ID: c5e9f2b3a1d4
Revises: b4d8e1a2f9c0
Create Date: 2026-12-01 23:25:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

from app.core.config import config

# revision identifiers, used by Alembic.
revision: str = "c5e9f2b3a1d4"
down_revision: str | Sequence[str] | None = "b4d8e1a2f9c0"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

SCHEMA = config.DB_SCHEMA


def upgrade() -> None:
    """Add normalized name keys and uniqueness constraints to prevent duplicate registrations."""
    op.add_column("destinations", sa.Column("name_key", sa.Text(), nullable=True), schema=SCHEMA)
    op.execute(sa.text(f"UPDATE {SCHEMA}.destinations SET name_key = lower(name)"))
    op.alter_column("destinations", "name_key", nullable=False, schema=SCHEMA)
    op.create_index(op.f("ix_destinations_name_key"), "destinations", ["name_key"], unique=False, schema=SCHEMA)
    op.create_unique_constraint("uq_destinations_name_gn", "destinations", ["name_key", "gn_identifier"], schema=SCHEMA)

    op.add_column("facilities", sa.Column("name_key", sa.Text(), nullable=True), schema=SCHEMA)
    op.execute(sa.text(f"UPDATE {SCHEMA}.facilities SET name_key = lower(name)"))
    op.alter_column("facilities", "name_key", nullable=False, schema=SCHEMA)
    op.create_index(op.f("ix_facilities_name_key"), "facilities", ["name_key"], unique=False, schema=SCHEMA)
    op.create_unique_constraint(
        "uq_facilities_name_coords", "facilities", ["name_key", "latitude", "longitude"], schema=SCHEMA
    )

    op.create_index(
        "uq_source_references_dest_url",
        "source_references",
        ["destination_id", "url"],
        unique=True,
        schema=SCHEMA,
        postgresql_where=sa.text("destination_id IS NOT NULL"),
    )
    op.create_index(
        "uq_source_references_fac_url",
        "source_references",
        ["facility_id", "url"],
        unique=True,
        schema=SCHEMA,
        postgresql_where=sa.text("facility_id IS NOT NULL"),
    )


def downgrade() -> None:
    """Remove uniqueness constraints and normalized name keys."""
    op.drop_index("uq_source_references_fac_url", table_name="source_references", schema=SCHEMA)
    op.drop_index("uq_source_references_dest_url", table_name="source_references", schema=SCHEMA)

    op.drop_constraint("uq_facilities_name_coords", "facilities", type_="unique", schema=SCHEMA)
    op.drop_index(op.f("ix_facilities_name_key"), table_name="facilities", schema=SCHEMA)
    op.drop_column("facilities", "name_key", schema=SCHEMA)

    op.drop_constraint("uq_destinations_name_gn", "destinations", type_="unique", schema=SCHEMA)
    op.drop_index(op.f("ix_destinations_name_key"), table_name="destinations", schema=SCHEMA)
    op.drop_column("destinations", "name_key", schema=SCHEMA)
