"""Application use cases for the favorite_places module."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID

from app.modules.favorite_places.application.ports import (
    EventPublisher,
    FavoritePlacePage,
    FavoritePlaceRepository,
    PlaceCatalog,
    ProfileAccess,
)
from app.modules.favorite_places.domain.entities import FavoritePlace
from app.modules.favorite_places.domain.policies import (
    ensure_favorite_belongs_to_profile,
    ensure_place_type_is_valid,
)

Clock = Callable[[], datetime]


def utc_now() -> datetime:
    return datetime.now(UTC)


@dataclass(frozen=True, slots=True)
class SaveFavoritePlaceCommand:
    place_type: str
    place_ref: UUID


class FavoritePlaceUseCases:
    def __init__(
        self,
        repository: FavoritePlaceRepository,
        profile_access: ProfileAccess,
        place_catalog: PlaceCatalog,
        events: EventPublisher,
        max_favorites_per_profile: int | None = None,
        clock: Clock = utc_now,
    ) -> None:
        self.repository = repository
        self.profile_access = profile_access
        self.place_catalog = place_catalog
        self.events = events
        self.max_favorites_per_profile = max_favorites_per_profile
        self.clock = clock

    async def save_favorite(self, identity_user_id: UUID, command: SaveFavoritePlaceCommand) -> FavoritePlace:
        place_type = ensure_place_type_is_valid(command.place_type)
        profile_id = await self.profile_access.get_profile_id_for_identity(identity_user_id)
        place_exists = await self.place_catalog.exists(place_type, command.place_ref)
        already_favorited = await self.repository.exists(profile_id, place_type, command.place_ref)
        current_count = (
            await self.repository.count_by_profile_id(profile_id) if self.max_favorites_per_profile is not None else 0
        )
        favorite = FavoritePlace.save(
            profile_id=profile_id,
            place_type=place_type,
            place_ref=command.place_ref,
            place_exists=place_exists,
            already_favorited=already_favorited,
            current_count=current_count,
            max_favorites=self.max_favorites_per_profile,
            at=self.clock(),
        )
        await self.repository.add(favorite)
        self.events.publish_after_commit(favorite.pull_events())
        return favorite

    async def list_favorites(self, identity_user_id: UUID, *, offset: int, limit: int) -> FavoritePlacePage:
        profile_id = await self.profile_access.get_profile_id_for_identity(identity_user_id)
        return await self.repository.list_by_profile_id(profile_id, offset=offset, limit=limit)

    async def get_favorite(self, identity_user_id: UUID, favorite_id: UUID) -> FavoritePlace:
        profile_id = await self.profile_access.get_profile_id_for_identity(identity_user_id)
        favorite = await self.repository.get(favorite_id)
        ensure_favorite_belongs_to_profile(favorite, profile_id)
        return favorite

    async def remove_favorite(self, identity_user_id: UUID, favorite_id: UUID) -> None:
        profile_id = await self.profile_access.get_profile_id_for_identity(identity_user_id)
        favorite = await self.repository.get(favorite_id)
        favorite.remove(profile_id=profile_id, at=self.clock())
        await self.repository.delete(favorite.id)
        self.events.publish_after_commit(favorite.pull_events())
