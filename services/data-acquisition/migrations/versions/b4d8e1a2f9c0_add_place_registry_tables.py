"""add destination facility category and source reference tables

Revision ID: b4d8e1a2f9c0
Revises: a3c7fdf50eea
Create Date: 2026-12-01 22:40:00.000000

"""

from collections.abc import Sequence
from uuid import uuid4

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

from app.core.config import config

# revision identifiers, used by Alembic.
revision: str = "b4d8e1a2f9c0"
down_revision: str | Sequence[str] | None = "a3c7fdf50eea"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

SCHEMA = config.DB_SCHEMA

_SEED_CATEGORIES: tuple[tuple[str, str, str], ...] = (
    # 15 destination categories
    ("BEACH_COASTAL", "Beach & Coastal", "destination"),
    ("CAMPING", "Camping", "destination"),
    ("CULTURAL_HERITAGE", "Cultural & Heritage", "destination"),
    ("ECO_TOURISM", "Eco Tourism", "destination"),
    ("HIKING_TREKKING", "Hiking & Trekking", "destination"),
    ("HISTORICAL_MONUMENT", "Historical Monument", "destination"),
    ("ISLAND_MARINE", "Island & Marine", "destination"),
    ("LAKE_RESERVOIR", "Lake & Reservoir", "destination"),
    ("MOUNTAIN_SCENIC", "Mountain & Scenic Viewpoint", "destination"),
    ("NATURE_EXPLORATION", "Nature Exploration", "destination"),
    ("RELIGIOUS_SITE", "Religious Site", "destination"),
    ("URBAN_ATTRACTION", "Urban Attraction", "destination"),
    ("WATERFALL", "Waterfall", "destination"),
    ("WELLNESS_AYURVEDA", "Wellness & Ayurveda", "destination"),
    ("WILDLIFE_SAFARI", "Wildlife & Safari", "destination"),
    # 12 facility categories
    ("ACCOMMODATION_FACILITIES", "Accommodation", "facility"),
    ("ATM_BANKING", "ATM & Banking", "facility"),
    ("EV_CHARGING", "EV Charging", "facility"),
    ("FIRST_AID_MEDICAL", "First Aid & Medical", "facility"),
    ("FOOD_BEVERAGE_FACILITIES", "Food & Beverage", "facility"),
    ("FUEL_STATION", "Fuel Station", "facility"),
    ("GUIDE_SERVICE", "Guide Service", "facility"),
    ("PARKING_FACILITIES", "Parking", "facility"),
    ("PUBLIC_RESTROOM", "Public Restroom", "facility"),
    ("PUBLIC_TRANSPORT", "Public Transport", "facility"),
    ("SOUVENIR_RETAIL", "Souvenir & Retail", "facility"),
    ("VISITOR_INFORMATION", "Visitor Information", "facility"),
)


def upgrade() -> None:
    """Create the 7 place-registry tables and seed the 27 fixed categories."""
    op.create_table(
        "destinations",
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("gn_identifier", sa.String(length=100), nullable=False),
        sa.Column("latitude", sa.Float(), nullable=False),
        sa.Column("longitude", sa.Float(), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("version", sa.Integer(), server_default="1", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        schema=SCHEMA,
    )
    op.create_index(
        op.f("ix_destinations_gn_identifier"), "destinations", ["gn_identifier"], unique=False, schema=SCHEMA
    )
    op.create_index(op.f("ix_destinations_status"), "destinations", ["status"], unique=False, schema=SCHEMA)

    op.create_table(
        "facilities",
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("latitude", sa.Float(), nullable=False),
        sa.Column("longitude", sa.Float(), nullable=False),
        sa.Column("details", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("version", sa.Integer(), server_default="1", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        schema=SCHEMA,
    )
    op.create_index(op.f("ix_facilities_status"), "facilities", ["status"], unique=False, schema=SCHEMA)

    op.create_table(
        "categories",
        sa.Column("code", sa.String(length=100), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("type", sa.String(length=16), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("version", sa.Integer(), server_default="1", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("code"),
        schema=SCHEMA,
    )

    op.create_table(
        "destination_categories",
        sa.Column("destination_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("category_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.ForeignKeyConstraint(["category_id"], [f"{SCHEMA}.categories.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["destination_id"], [f"{SCHEMA}.destinations.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("destination_id", "category_id"),
        schema=SCHEMA,
    )

    op.create_table(
        "facility_categories",
        sa.Column("facility_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("category_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.ForeignKeyConstraint(["category_id"], [f"{SCHEMA}.categories.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["facility_id"], [f"{SCHEMA}.facilities.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("facility_id", "category_id"),
        schema=SCHEMA,
    )

    op.create_table(
        "destination_facilities",
        sa.Column("destination_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("facility_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("distance_meters", sa.Float(), nullable=False),
        sa.Column("distance_type", sa.String(length=32), nullable=False),
        sa.ForeignKeyConstraint(["destination_id"], [f"{SCHEMA}.destinations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["facility_id"], [f"{SCHEMA}.facilities.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("destination_id", "facility_id"),
        schema=SCHEMA,
    )

    op.create_table(
        "source_references",
        sa.Column("url", sa.String(length=2048), nullable=False),
        sa.Column("destination_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("facility_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("collected_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("verification_status", sa.String(length=16), nullable=False),
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("version", sa.Integer(), server_default="1", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint(
            "(destination_id IS NOT NULL) <> (facility_id IS NOT NULL)",
            name="ck_source_references_single_owner",
        ),
        sa.ForeignKeyConstraint(["destination_id"], [f"{SCHEMA}.destinations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["facility_id"], [f"{SCHEMA}.facilities.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        schema=SCHEMA,
    )
    op.create_index(
        op.f("ix_source_references_destination_id"),
        "source_references",
        ["destination_id"],
        unique=False,
        schema=SCHEMA,
    )
    op.create_index(
        op.f("ix_source_references_facility_id"), "source_references", ["facility_id"], unique=False, schema=SCHEMA
    )

    categories_table = sa.table(
        "categories",
        sa.column("id", postgresql.UUID(as_uuid=True)),
        sa.column("code", sa.String(length=100)),
        sa.column("name", sa.String(length=160)),
        sa.column("type", sa.String(length=16)),
        sa.column("is_active", sa.Boolean()),
        schema=SCHEMA,
    )
    stmt = postgresql.insert(categories_table).values(
        [
            {"id": uuid4(), "code": code, "name": name, "type": cat_type, "is_active": True}
            for code, name, cat_type in _SEED_CATEGORIES
        ]
    )
    op.execute(stmt.on_conflict_do_nothing(index_elements=["code"]))


def downgrade() -> None:
    """Drop the 7 place-registry tables."""
    op.drop_index(op.f("ix_source_references_facility_id"), table_name="source_references", schema=SCHEMA)
    op.drop_index(op.f("ix_source_references_destination_id"), table_name="source_references", schema=SCHEMA)
    op.drop_table("source_references", schema=SCHEMA)
    op.drop_table("destination_facilities", schema=SCHEMA)
    op.drop_table("facility_categories", schema=SCHEMA)
    op.drop_table("destination_categories", schema=SCHEMA)
    op.drop_table("categories", schema=SCHEMA)
    op.drop_index(op.f("ix_facilities_status"), table_name="facilities", schema=SCHEMA)
    op.drop_table("facilities", schema=SCHEMA)
    op.drop_index(op.f("ix_destinations_status"), table_name="destinations", schema=SCHEMA)
    op.drop_index(op.f("ix_destinations_gn_identifier"), table_name="destinations", schema=SCHEMA)
    op.drop_table("destinations", schema=SCHEMA)
