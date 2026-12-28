"""Domain entity for the favorite_places module."""

from dataclasses import dataclass, field
from datetime import datetime
from uuid import UUID, uuid4

from app.modules.favorite_places.domain.events import DomainEvent, FavoritePlaceRemoved, FavoritePlaceSaved
from app.modules.favorite_places.domain.policies import (
    ensure_favorite_belongs_to_profile,
    ensure_favorite_is_not_duplicated,
    ensure_favorite_limit_not_exceeded,
    ensure_place_reference_is_valid,
)
from app.modules.favorite_places.domain.value_objects import PlaceType


@dataclass(slots=True)
class FavoritePlace:
    """Aggregate root representing a saved favorite destination or facility."""

    id: UUID
    profile_id: UUID
    place_type: PlaceType
    place_ref: UUID
    created_at: datetime | None = None
    _events: list[DomainEvent] = field(default_factory=list, repr=False, compare=False)

    @classmethod
    def save(
        cls,
        *,
        profile_id: UUID,
        place_type: PlaceType,
        place_ref: UUID,
        place_exists: bool,
        already_favorited: bool,
        current_count: int,
        max_favorites: int | None,
        at: datetime,
    ) -> "FavoritePlace":
        ensure_place_reference_is_valid(place_type, place_ref, exists=place_exists)
        ensure_favorite_is_not_duplicated(profile_id, place_type, place_ref, exists=already_favorited)
        ensure_favorite_limit_not_exceeded(current_count, limit=max_favorites)
        favorite = cls(
            id=uuid4(),
            profile_id=profile_id,
            place_type=place_type,
            place_ref=place_ref,
            created_at=at,
        )
        favorite._events.append(
            FavoritePlaceSaved(
                favorite_place_id=favorite.id,
                profile_id=profile_id,
                place_type=place_type.value,
                place_ref=place_ref,
                occurred_at=at,
            )
        )
        return favorite

    def remove(self, *, profile_id: UUID, at: datetime) -> None:
        ensure_favorite_belongs_to_profile(self, profile_id)
        self._events.append(
            FavoritePlaceRemoved(
                favorite_place_id=self.id,
                profile_id=self.profile_id,
                place_type=self.place_type.value,
                place_ref=self.place_ref,
                occurred_at=at,
            )
        )

    def pull_events(self) -> list[DomainEvent]:
        events, self._events = self._events, []
        return events
