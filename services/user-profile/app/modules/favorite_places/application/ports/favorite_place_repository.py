"""Repository port for FavoritePlace entities."""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from uuid import UUID

from app.modules.favorite_places.domain.entities import FavoritePlace
from app.modules.favorite_places.domain.value_objects import PlaceType


@dataclass(frozen=True, slots=True)
class FavoritePlacePage:
    """One page of favorite places for a profile."""

    items: list[FavoritePlace]
    total: int


class FavoritePlaceRepository(ABC):
    @abstractmethod
    async def add(self, favorite: FavoritePlace) -> None:
        """Store a new favorite place."""

    @abstractmethod
    async def get(self, favorite_id: UUID) -> FavoritePlace:
        """Load by ID; raises FavoritePlaceNotFound if missing."""

    @abstractmethod
    async def list_by_profile_id(self, profile_id: UUID, *, offset: int, limit: int) -> FavoritePlacePage:
        """Return a paginated list of favorite places for one profile."""

    @abstractmethod
    async def exists(self, profile_id: UUID, place_type: PlaceType, place_ref: UUID) -> bool:
        """Check duplicate favorite."""

    @abstractmethod
    async def count_by_profile_id(self, profile_id: UUID) -> int:
        """Count favorites for optional limit enforcement."""

    @abstractmethod
    async def delete(self, favorite_id: UUID) -> None:
        """Remove a favorite place; raises FavoritePlaceNotFound if missing."""
