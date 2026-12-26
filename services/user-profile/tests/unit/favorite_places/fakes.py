"""In-memory fake ports for favorite_places unit tests."""

from collections.abc import Sequence
from uuid import UUID

from app.modules.favorite_places.application.ports import (
    EventPublisher,
    FavoritePlacePage,
    FavoritePlaceRepository,
    PlaceCatalog,
    ProfileAccess,
)
from app.modules.favorite_places.domain.entities import FavoritePlace
from app.modules.favorite_places.domain.events import DomainEvent
from app.modules.favorite_places.domain.exceptions import (
    FavoritePlaceAlreadyExists,
    FavoritePlaceNotFound,
    ProfileNotFound,
)
from app.modules.favorite_places.domain.value_objects import PlaceType


class FakeFavoritePlaceRepository(FavoritePlaceRepository):
    def __init__(self) -> None:
        self.items: dict[UUID, FavoritePlace] = {}

    async def add(self, favorite: FavoritePlace) -> None:
        if await self.exists(favorite.profile_id, favorite.place_type, favorite.place_ref):
            raise FavoritePlaceAlreadyExists("Favorite place already exists")
        self.items[favorite.id] = favorite

    async def get(self, favorite_id: UUID) -> FavoritePlace:
        if favorite_id not in self.items:
            raise FavoritePlaceNotFound()
        return self.items[favorite_id]

    async def list_by_profile_id(self, profile_id: UUID, *, offset: int, limit: int) -> FavoritePlacePage:
        matching = [f for f in self.items.values() if f.profile_id == profile_id]
        return FavoritePlacePage(items=matching[offset : offset + limit], total=len(matching))

    async def exists(self, profile_id: UUID, place_type: PlaceType, place_ref: UUID) -> bool:
        return any(
            f.profile_id == profile_id and f.place_type == place_type and f.place_ref == place_ref
            for f in self.items.values()
        )

    async def count_by_profile_id(self, profile_id: UUID) -> int:
        return sum(1 for f in self.items.values() if f.profile_id == profile_id)

    async def delete(self, favorite_id: UUID) -> None:
        if favorite_id not in self.items:
            raise FavoritePlaceNotFound()
        del self.items[favorite_id]


class FakeProfileAccess(ProfileAccess):
    def __init__(self, mapping: dict[UUID, UUID] | None = None) -> None:
        self.mapping = mapping if mapping is not None else {}

    async def get_profile_id_for_identity(self, identity_user_id: UUID) -> UUID:
        if identity_user_id not in self.mapping:
            raise ProfileNotFound()
        return self.mapping[identity_user_id]

    async def profile_exists(self, profile_id: UUID) -> bool:
        return profile_id in self.mapping.values()


class FakePlaceCatalog(PlaceCatalog):
    def __init__(self, valid_places: set[tuple[PlaceType, UUID]] | None = None) -> None:
        self.valid_places = valid_places if valid_places is not None else set()

    async def exists(self, place_type: PlaceType, place_ref: UUID) -> bool:
        return (place_type, place_ref) in self.valid_places


class FakeEventPublisher(EventPublisher):
    def __init__(self) -> None:
        self.published: list[DomainEvent] = []

    def publish_after_commit(self, events: Sequence[DomainEvent]) -> None:
        self.published.extend(events)
