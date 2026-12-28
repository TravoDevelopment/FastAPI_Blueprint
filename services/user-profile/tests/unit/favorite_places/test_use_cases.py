"""Unit tests for FavoritePlaceUseCases."""

from datetime import UTC, datetime
from uuid import uuid4

import pytest

from app.modules.favorite_places.application.use_cases import FavoritePlaceUseCases, SaveFavoritePlaceCommand
from app.modules.favorite_places.domain.exceptions import (
    FavoritePlaceAlreadyExists,
    FavoritePlaceLimitExceeded,
    FavoritePlaceNotFound,
    PlaceReferenceNotFound,
    ProfileNotFound,
    ProfileOwnershipViolation,
)
from app.modules.favorite_places.domain.value_objects import PlaceType
from tests.unit.favorite_places.fakes import (
    FakeEventPublisher,
    FakeFavoritePlaceRepository,
    FakePlaceCatalog,
    FakeProfileAccess,
)

NOW = datetime(2026, 12, 25, 10, 0, tzinfo=UTC)


async def test_save_list_get_and_remove_favorite_place() -> None:
    """User can save, list, get, and remove their own favorite places."""
    identity_id = uuid4()
    profile_id = uuid4()
    place_ref = uuid4()
    events = FakeEventPublisher()
    use_cases = FavoritePlaceUseCases(
        repository=FakeFavoritePlaceRepository(),
        profile_access=FakeProfileAccess({identity_id: profile_id}),
        place_catalog=FakePlaceCatalog({(PlaceType.DESTINATION, place_ref)}),
        events=events,
        max_favorites_per_profile=2,
        clock=lambda: NOW,
    )

    saved = await use_cases.save_favorite(
        identity_id,
        SaveFavoritePlaceCommand(place_type="destination", place_ref=place_ref),
    )
    assert saved.profile_id == profile_id
    assert len(events.published) == 1

    with pytest.raises(FavoritePlaceAlreadyExists):
        await use_cases.save_favorite(
            identity_id,
            SaveFavoritePlaceCommand(place_type="destination", place_ref=place_ref),
        )

    page = await use_cases.list_favorites(identity_id, offset=0, limit=10)
    assert page.total == 1
    assert page.items[0].id == saved.id

    loaded = await use_cases.get_favorite(identity_id, saved.id)
    assert loaded.id == saved.id

    other_identity = uuid4()
    use_cases.profile_access.mapping[other_identity] = uuid4()  # type: ignore[attr-defined]
    with pytest.raises(ProfileOwnershipViolation):
        await use_cases.get_favorite(other_identity, saved.id)

    await use_cases.remove_favorite(identity_id, saved.id)
    with pytest.raises(FavoritePlaceNotFound):
        await use_cases.get_favorite(identity_id, saved.id)


async def test_favorite_place_errors_and_limit() -> None:
    """Missing profile, missing place reference, and exceeding max_favorites raise expected domain errors."""
    identity_id = uuid4()
    profile_id = uuid4()
    place_a = uuid4()
    place_b = uuid4()
    use_cases = FavoritePlaceUseCases(
        repository=FakeFavoritePlaceRepository(),
        profile_access=FakeProfileAccess({identity_id: profile_id}),
        place_catalog=FakePlaceCatalog({(PlaceType.FACILITY, place_a), (PlaceType.FACILITY, place_b)}),
        events=FakeEventPublisher(),
        max_favorites_per_profile=1,
        clock=lambda: NOW,
    )

    with pytest.raises(ProfileNotFound):
        await use_cases.save_favorite(
            uuid4(),
            SaveFavoritePlaceCommand(place_type="facility", place_ref=place_a),
        )

    with pytest.raises(PlaceReferenceNotFound):
        await use_cases.save_favorite(
            identity_id,
            SaveFavoritePlaceCommand(place_type="facility", place_ref=uuid4()),
        )

    await use_cases.save_favorite(identity_id, SaveFavoritePlaceCommand(place_type="facility", place_ref=place_a))
    with pytest.raises(FavoritePlaceLimitExceeded):
        await use_cases.save_favorite(identity_id, SaveFavoritePlaceCommand(place_type="facility", place_ref=place_b))
