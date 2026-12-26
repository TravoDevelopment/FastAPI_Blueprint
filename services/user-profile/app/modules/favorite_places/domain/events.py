"""Domain events for the favorite_places module."""

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID


@dataclass(frozen=True, slots=True)
class DomainEvent:
    favorite_place_id: UUID
    profile_id: UUID
    occurred_at: datetime

    @property
    def name(self) -> str:
        return type(self).__name__


@dataclass(frozen=True, slots=True)
class FavoritePlaceSaved(DomainEvent):
    place_type: str
    place_ref: UUID


@dataclass(frozen=True, slots=True)
class FavoritePlaceRemoved(DomainEvent):
    place_type: str
    place_ref: UUID
