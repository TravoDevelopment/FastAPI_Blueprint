"""
DATABASE TABLE (SQLAlchemy model): how an AcquisitionSource is stored. Only the repository uses this class.

`source_urls` is stored as a JSONB column (bounded list of ≤ 100 URLs, ≤ 2,048 bytes each).
`AuditColumnsMixin` adds `id`, `created_at`, and `updated_at`. Audit actor UUIDs (created_by,
updated_by) are stored as plain columns — no FK to identity service.

After changing this class: `uv run alembic revision --autogenerate -m "..."`, review it, `uv run task upgrade`.
"""

from datetime import datetime
from typing import Any
from uuid import UUID

from pgvector.sqlalchemy import Vector
from platform_kit.persistence import AuditColumnsMixin
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Index,
    String,
    Table,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.config import config
from app.db import Base

SCHEMA = config.DB_SCHEMA


class AcquisitionSourceModel(AuditColumnsMixin, Base):
    __tablename__ = "acquisition_sources"

    # Display name (3–120 chars); unique via name_key below
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    # Unicode casefolding can expand the display name beyond 120 characters.
    name_key: Mapped[str] = mapped_column(Text, nullable=False, unique=True, index=True)
    # Optional free text, up to 2,000 chars; NULL when blank
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Whether this source may be used for scraping jobs
    is_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, index=True)
    # JSONB list of canonical HTTPS URL strings (≤ 100 items, ≤ 2,048 bytes each)
    source_urls: Mapped[list[str]] = mapped_column(JSONB, nullable=False)
    # Audit actors (identity-service UUIDs; no FK across services)
    created_by: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    updated_by: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)


class DestinationModel(AuditColumnsMixin, Base):
    __tablename__ = "destinations"
    __table_args__ = (UniqueConstraint("name_key", "gn_identifier", name="uq_destinations_name_gn"),)

    name: Mapped[str] = mapped_column(String(160), nullable=False)
    name_key: Mapped[str] = mapped_column(Text, nullable=False, index=True)
    gn_identifier: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    description: Mapped[dict[str, str]] = mapped_column(JSONB, nullable=False, default=dict)
    youtube_urls: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    image_urls: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    status: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    payload: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
        default=dict,
        server_default=text("'{}'::jsonb"),
    )


class FacilityModel(AuditColumnsMixin, Base):
    __tablename__ = "facilities"
    __table_args__ = (UniqueConstraint("name_key", "latitude", "longitude", name="uq_facilities_name_coords"),)

    name: Mapped[str] = mapped_column(String(160), nullable=False)
    name_key: Mapped[str] = mapped_column(Text, nullable=False, index=True)
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    details: Mapped[dict[str, str]] = mapped_column(JSONB, nullable=False, default=dict)
    status: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    payload: Mapped[dict[str, Any]] = mapped_column(
        JSONB,
        nullable=False,
        default=dict,
        server_default=text("'{}'::jsonb"),
    )


class CategoryModel(AuditColumnsMixin, Base):
    __tablename__ = "categories"

    code: Mapped[str] = mapped_column(String(100), nullable=False, unique=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    type: Mapped[str] = mapped_column(String(16), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    parent_category_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey(f"{SCHEMA}.categories.id", ondelete="RESTRICT"),
        nullable=True,
        index=True,
    )

    parent: Mapped["CategoryModel | None"] = relationship(
        "CategoryModel",
        remote_side="CategoryModel.id",
        back_populates="children",
    )
    children: Mapped[list["CategoryModel"]] = relationship(
        "CategoryModel",
        back_populates="parent",
    )


destination_categories = Table(
    "destination_categories",
    Base.metadata,
    Column(
        "destination_id",
        PG_UUID(as_uuid=True),
        ForeignKey(f"{SCHEMA}.destinations.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Column(
        "category_id",
        PG_UUID(as_uuid=True),
        ForeignKey(f"{SCHEMA}.categories.id", ondelete="RESTRICT"),
        primary_key=True,
    ),
)

facility_categories = Table(
    "facility_categories",
    Base.metadata,
    Column(
        "facility_id",
        PG_UUID(as_uuid=True),
        ForeignKey(f"{SCHEMA}.facilities.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Column(
        "category_id",
        PG_UUID(as_uuid=True),
        ForeignKey(f"{SCHEMA}.categories.id", ondelete="RESTRICT"),
        primary_key=True,
    ),
)


class DestinationFacilityModel(Base):
    __tablename__ = "destination_facilities"

    destination_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey(f"{SCHEMA}.destinations.id", ondelete="CASCADE"),
        primary_key=True,
    )
    facility_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey(f"{SCHEMA}.facilities.id", ondelete="CASCADE"),
        primary_key=True,
    )
    distance_meters: Mapped[float] = mapped_column(Float, nullable=False)
    distance_type: Mapped[str] = mapped_column(String(32), nullable=False, default="haversine")


class SourceReferenceModel(AuditColumnsMixin, Base):
    __tablename__ = "source_references"
    __table_args__ = (
        CheckConstraint(
            "(destination_id IS NOT NULL) <> (facility_id IS NOT NULL)",
            name="ck_source_references_single_owner",
        ),
        Index(
            "uq_source_references_dest_url",
            "destination_id",
            "url",
            unique=True,
            postgresql_where=text("destination_id IS NOT NULL"),
        ),
        Index(
            "uq_source_references_fac_url",
            "facility_id",
            "url",
            unique=True,
            postgresql_where=text("facility_id IS NOT NULL"),
        ),
    )

    url: Mapped[str] = mapped_column(String(2048), nullable=False)
    destination_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey(f"{SCHEMA}.destinations.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    facility_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey(f"{SCHEMA}.facilities.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    collected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    verification_status: Mapped[str] = mapped_column(String(16), nullable=False, default="pending")


class RegistryEmbeddingModel(AuditColumnsMixin, Base):
    __tablename__ = "registry_embeddings"
    __table_args__ = (
        UniqueConstraint(
            "entity_type",
            "entity_id",
            "property_name",
            "embedding_type",
            name="uq_registry_embeddings_key",
        ),
    )

    entity_type: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    entity_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False, index=True)
    property_name: Mapped[str] = mapped_column(String(120), nullable=False)
    embedding_type: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    model_name: Mapped[str] = mapped_column(String(100), nullable=False)
    embedding: Mapped[list[float]] = mapped_column(Vector(config.EMBEDDING_DIMENSIONS), nullable=False)
