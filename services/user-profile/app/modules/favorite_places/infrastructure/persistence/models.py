"""SQLAlchemy ORM model for the favorite_places module."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import String, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import TIMESTAMP
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class FavoritePlaceModel(Base):
    __tablename__ = "favorite_places"
    __table_args__ = (
        UniqueConstraint("profile_id", "place_type", "place_ref", name="uq_favorite_places_profile_place"),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True)
    profile_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False, index=True)
    place_type: Mapped[str] = mapped_column(String(32), nullable=False)
    place_ref: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
