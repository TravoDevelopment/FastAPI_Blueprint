"""Business rules and policies for the favorite_places module."""

from typing import TYPE_CHECKING
from uuid import UUID

from app.modules.favorite_places.domain.exceptions import (
    FavoritePlaceAlreadyExists,
    FavoritePlaceLimitExceeded,
    PlaceReferenceNotFound,
    ProfileNotFound,
    ProfileOwnershipViolation,
)
from app.modules.favorite_places.domain.value_objects import PlaceType

if TYPE_CHECKING:
    from app.modules.favorite_places.domain.entities import FavoritePlace


def ensure_profile_exists(*, exists: bool) -> None:
    """Ensure the referenced profile exists."""
    if not exists:
        raise ProfileNotFound()


def ensure_profile_ownership(profile_id: UUID, expected_profile_id: UUID) -> None:
    """Ensure the acting profile matches the expected profile."""
    if profile_id != expected_profile_id:
        raise ProfileOwnershipViolation("You do not own this profile")


def ensure_place_type_is_valid(raw_place_type: str) -> PlaceType:
    """Parse and validate place_type."""
    return PlaceType.parse(raw_place_type)


def ensure_place_reference_is_valid(place_type: PlaceType, place_ref: UUID, *, exists: bool) -> None:
    """Ensure the destination or facility exists in Data Acquisition."""
    if not exists:
        raise PlaceReferenceNotFound(f"{place_type.value.capitalize()} {place_ref} was not found")


def ensure_favorite_is_not_duplicated(
    profile_id: UUID,
    place_type: PlaceType,
    place_ref: UUID,
    *,
    exists: bool,
) -> None:
    """Ensure the place is not already saved for this profile."""
    if exists:
        raise FavoritePlaceAlreadyExists(
            f"{place_type.value.capitalize()} {place_ref} is already saved for profile {profile_id}"
        )


def ensure_favorite_belongs_to_profile(favorite: "FavoritePlace", profile_id: UUID) -> None:
    """Ensure the favorite place belongs to the caller's profile."""
    if favorite.profile_id != profile_id:
        raise ProfileOwnershipViolation("You do not own this favorite place")


def ensure_favorite_limit_not_exceeded(current_count: int, *, limit: int | None) -> None:
    """Ensure the optional per-profile favorite limit is not exceeded."""
    if limit is not None and current_count >= limit:
        raise FavoritePlaceLimitExceeded(f"Favorite place limit of {limit} reached")
