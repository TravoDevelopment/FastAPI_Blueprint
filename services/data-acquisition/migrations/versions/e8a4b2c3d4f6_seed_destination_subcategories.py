"""seed destination subcategories

Revision ID: e8a4b2c3d4f6
Revises: d7f3a9c1e2b5
Create Date: 2026-12-26 09:05:00.000000

"""

import re
from collections.abc import Sequence
from uuid import uuid4

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

from app.core.config import config

# revision identifiers, used by Alembic.
revision: str = "e8a4b2c3d4f6"
down_revision: str | Sequence[str] | None = "d7f3a9c1e2b5"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

SCHEMA = config.DB_SCHEMA

_SUBCATEGORY_GROUPS: tuple[tuple[str, tuple[str, ...]], ...] = (
    (
        "BEACH_COASTAL",
        ("Sandy Beaches", "Coral Reefs", "Snorkeling Spots", "Surfing Beaches", "Coastal Lagoons"),
    ),
    (
        "CAMPING",
        ("Beach Camping", "Forest Camping", "Mountain Camping", "Lakeside Camping", "Glamping"),
    ),
    (
        "CULTURAL_HERITAGE",
        (
            "Traditional Villages",
            "Cultural Museums",
            "Archaeological Sites",
            "Traditional Arts & Crafts",
            "Cultural Festivals",
        ),
    ),
    (
        "ECO_TOURISM",
        ("Eco Resorts", "Eco Lodges", "Conservation Areas", "Community-Based Tourism", "Nature Retreats"),
    ),
    (
        "HIKING_TREKKING",
        ("Mountain Hiking", "Forest Hiking", "Waterfall Hiking", "Nature Trails", "Long-Distance Trekking"),
    ),
    (
        "HISTORICAL_MONUMENT",
        ("Ancient Ruins", "Fortresses", "Colonial Buildings", "Ancient Palaces", "Archaeological Monuments"),
    ),
    (
        "ISLAND_MARINE",
        ("Small Islands", "Uninhabited Islands", "Marine National Parks", "Coral Islands", "Marine Sanctuaries"),
    ),
    (
        "LAKE_RESERVOIR",
        ("Natural Lakes", "Reservoirs", "Tank Systems", "Wetlands", "Lakeside Viewpoints"),
    ),
    (
        "MOUNTAIN_SCENIC",
        ("Mountain Peaks", "Mountain Ranges", "Panoramic Viewpoints", "Scenic Valleys", "Mountain Passes"),
    ),
    (
        "NATURE_EXPLORATION",
        ("Rainforests", "Cloud Forests", "Botanical Gardens", "Nature Reserves", "Biodiversity Hotspots"),
    ),
    (
        "RELIGIOUS_SITE",
        ("Buddhist Temples", "Hindu Temples", "Churches", "Mosques", "Pilgrimage Sites"),
    ),
    (
        "URBAN_ATTRACTION",
        ("City Landmarks", "Shopping Districts", "Street Markets", "Urban Parks", "Art Galleries"),
    ),
    (
        "WATERFALL",
        (
            "Natural Waterfalls",
            "Multi-Tier Waterfalls",
            "Seasonal Waterfalls",
            "Forest Waterfalls",
            "Mountain Waterfalls",
        ),
    ),
    (
        "WELLNESS_AYURVEDA",
        (
            "Ayurvedic Treatment Centres",
            "Ayurvedic Spas",
            "Yoga Retreats",
            "Meditation Centres",
            "Wellness Resorts",
        ),
    ),
    (
        "WILDLIFE_SAFARI",
        (
            "National Parks",
            "Wildlife Sanctuaries",
            "Birdwatching Sites",
            "Elephant Observation Areas",
            "Reptile Observation Areas",
        ),
    ),
)


def _to_code(name: str) -> str:
    return re.sub(r"[^A-Z0-9]+", "_", name.upper()).strip("_")


def _seed_rows() -> list[tuple[str, str, str]]:
    return [(parent_code, _to_code(name), name) for parent_code, names in _SUBCATEGORY_GROUPS for name in names]


def upgrade() -> None:
    """Seed the 75 destination subcategories linked to their parent categories."""
    categories_table = sa.table(
        "categories",
        sa.column("id", postgresql.UUID(as_uuid=True)),
        sa.column("code", sa.String(length=100)),
        sa.column("name", sa.String(length=160)),
        sa.column("type", sa.String(length=16)),
        sa.column("is_active", sa.Boolean()),
        sa.column("parent_category_id", postgresql.UUID(as_uuid=True)),
        schema=SCHEMA,
    )
    rows = [
        {
            "id": uuid4(),
            "code": code,
            "name": name,
            "type": "destination",
            "is_active": True,
            "parent_category_id": (
                sa.select(categories_table.c.id).where(categories_table.c.code == parent_code).scalar_subquery()
            ),
        }
        for parent_code, code, name in _seed_rows()
    ]
    stmt = postgresql.insert(categories_table).values(rows)
    op.execute(stmt.on_conflict_do_nothing(index_elements=["code"]))


def downgrade() -> None:
    """Remove the 75 seeded destination subcategories."""
    categories_table = sa.table(
        "categories",
        sa.column("code", sa.String(length=100)),
        schema=SCHEMA,
    )
    codes = [code for _, code, _ in _seed_rows()]
    op.execute(categories_table.delete().where(categories_table.c.code.in_(codes)))
