"""SQLAlchemy ORM models for the user_profile module."""

from datetime import datetime
from uuid import UUID

from platform_kit.persistence import AuditColumnsMixin
from sqlalchemy import ForeignKey, String, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import JSONB, TIMESTAMP
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class UserProfileModel(AuditColumnsMixin, Base):
    __tablename__ = "user_profiles"

    identity_user_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False, unique=True, index=True)
    first_name: Mapped[str | None] = mapped_column(String(100), nullable=True)
    last_name: Mapped[str | None] = mapped_column(String(100), nullable=True)


class UserPreferencesModel(AuditColumnsMixin, Base):
    __tablename__ = "user_preferences"

    profile_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("user_profiles.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
        index=True,
    )
    preferred_transportation: Mapped[list[str] | None] = mapped_column(JSONB, nullable=True)
    preferred_accommodation: Mapped[list[str] | None] = mapped_column(JSONB, nullable=True)


class PreferredFeatureModel(Base):
    __tablename__ = "preferred_features"
    __table_args__ = (
        UniqueConstraint("preferences_id", "subcategory_ref", name="uq_preferred_features_preferences_subcategory"),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True)
    preferences_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("user_preferences.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    subcategory_ref: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
