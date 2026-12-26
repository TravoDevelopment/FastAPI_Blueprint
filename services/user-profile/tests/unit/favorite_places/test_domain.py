"""Unit tests for favorite_places domain entity, value objects, and policies."""

from datetime import UTC, datetime
from uuid import uuid4

import pytest

from app.modules.favorite_places.domain.entities import FavoritePlace
from app.modules.favorite_places.domain.exceptions import (
    FavoritePlaceAlreadyExists,
    FavoritePlaceLimitExceeded,
    InvalidPlaceType,
    PlaceReferenceNotFound,
    ProfileOwnershipViolation,
)
from app.modules.favorite_places.domain.value_objects import PlaceType

NOW = datetime(2026, 12, 25, 10, 0, tzinfo=UTC)


def test_place_type_parse() -> None:
    """PlaceType.parse normalizes valid types and rejects unsupported ones."""
    assert PlaceType.parse(" Destination ") is PlaceType.DESTINATION
    assert PlaceType.parse("FACILITY") is PlaceType.FACILITY
    with pytest.raises(InvalidPlaceType):
        PlaceType.parse("itinerary")


def test_favorite_place_save_and_remove_rules() -> None:
    """FavoritePlace.save enforces reference existence, uniqueness, limit, and ownership."""
    profile_id = uuid4()
    place_ref = uuid4()

    with pytest.raises(PlaceReferenceNotFound):
        FavoritePlace.save(
            profile_id=profile_id,
            place_type=PlaceType.DESTINATION,
            place_ref=place_ref,
            place_exists=False,
            already_favorited=False,
            current_count=0,
            max_favorites=None,
            at=NOW,
        )

    with pytest.raises(FavoritePlaceAlreadyExists):
        FavoritePlace.save(
            profile_id=profile_id,
            place_type=PlaceType.DESTINATION,
            place_ref=place_ref,
            place_exists=True,
            already_favorited=True,
            current_count=0,
            max_favorites=None,
            at=NOW,
        )

    with pytest.raises(FavoritePlaceLimitExceeded):
        FavoritePlace.save(
            profile_id=profile_id,
            place_type=PlaceType.DESTINATION,
            place_ref=place_ref,
            place_exists=True,
            already_favorited=False,
            current_count=5,
            max_favorites=5,
            at=NOW,
        )

    favorite = FavoritePlace.save(
        profile_id=profile_id,
        place_type=PlaceType.DESTINATION,
        place_ref=place_ref,
        place_exists=True,
        already_favorited=False,
        current_count=0,
        max_favorites=5,
        at=NOW,
    )
    assert len(favorite.pull_events()) == 1

    with pytest.raises(ProfileOwnershipViolation):
        favorite.remove(profile_id=uuid4(), at=NOW)
    favorite.remove(profile_id=profile_id, at=NOW)
    assert len(favorite.pull_events()) == 1
