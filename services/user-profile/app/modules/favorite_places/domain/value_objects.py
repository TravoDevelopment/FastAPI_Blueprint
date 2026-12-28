"""Value objects for the favorite_places module."""

from dataclasses import dataclass
from enum import StrEnum
from uuid import UUID

from app.modules.favorite_places.domain.exceptions import InvalidPlaceType


class PlaceType(StrEnum):
    DESTINATION = "destination"
    FACILITY = "facility"

    @classmethod
    def parse(cls, raw: str) -> "PlaceType":
        cleaned = raw.strip().lower()
        try:
            return cls(cleaned)
        except ValueError as exc:
            raise InvalidPlaceType(f"Unsupported place type: {raw}") from exc


@dataclass(frozen=True, slots=True)
class PlaceReference:
    """Logical reference to a Data Acquisition destination or facility."""

    place_type: PlaceType
    place_ref: UUID


@dataclass(frozen=True, slots=True)
class ProfileReference:
    """Logical reference to a UserProfile in this service."""

    value: UUID
