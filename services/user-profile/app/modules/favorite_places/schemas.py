"""HTTP Pydantic schemas for the favorite_places module."""

from datetime import datetime
from uuid import UUID

from platform_kit.http.pagination import CamelModel, PageInfo

from app.modules.favorite_places.domain.entities import FavoritePlace
from app.modules.favorite_places.domain.value_objects import PlaceType


class FavoritePlaceCreate(CamelModel):
    """Body of POST /v1/profiles/me/favorites."""

    place_type: str
    place_ref: UUID


class FavoritePlaceResponse(CamelModel):
    """Serialized FavoritePlace response."""

    id: UUID
    profile_id: UUID
    place_type: PlaceType
    place_ref: UUID
    created_at: datetime | None

    @classmethod
    def from_entity(cls, favorite: FavoritePlace) -> "FavoritePlaceResponse":
        return cls(
            id=favorite.id,
            profile_id=favorite.profile_id,
            place_type=favorite.place_type,
            place_ref=favorite.place_ref,
            created_at=favorite.created_at,
        )


class FavoritePlaceList(CamelModel):
    """Paginated list of favorite places."""

    items: list[FavoritePlaceResponse]
    page_info: PageInfo
