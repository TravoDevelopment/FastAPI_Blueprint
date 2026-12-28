from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import DateTime, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class GnDivisionModel(Base):
    """Persisted Sri Lanka Grama Niladhari (GN) division with balanced schedule group assignment."""

    __tablename__ = "gn_divisions"

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    gn_identifier: Mapped[str] = mapped_column(String(100), nullable=False, unique=True, index=True)
    gnd_code: Mapped[str] = mapped_column(String(100), nullable=False, default="")
    new_gnd_code: Mapped[str] = mapped_column(String(100), nullable=False, default="")
    name: Mapped[str] = mapped_column(String(160), nullable=False, index=True)
    dsd: Mapped[str] = mapped_column(String(160), nullable=False, default="")
    district: Mapped[str] = mapped_column(String(160), nullable=False, default="", index=True)
    group_index: Mapped[int] = mapped_column(Integer, nullable=False, default=1, index=True)
    group_name: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    geojson_geometry: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )
