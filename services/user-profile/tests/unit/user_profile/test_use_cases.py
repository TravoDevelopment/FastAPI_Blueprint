"""Unit tests for UserProfileUseCases."""

from datetime import UTC, datetime
from uuid import UUID, uuid4

import pytest

from app.modules.user_profile.application.use_cases import (
    CreateUserPreferencesCommand,
    CreateUserProfileCommand,
    UpdateUserPreferencesCommand,
    UpdateUserProfileCommand,
    UserProfileUseCases,
)
from app.modules.user_profile.domain.exceptions import (
    InvalidSubcategoryReference,
    PreferencesAlreadyExists,
    ProfileAlreadyExists,
    ProfileNotFound,
)
from tests.unit.user_profile.fakes import (
    FakeCategoryCatalog,
    FakeEventPublisher,
    FakePreferredFeatureRepository,
    FakeUserPreferencesRepository,
    FakeUserProfileRepository,
)

NOW = datetime(2026, 12, 25, 10, 0, tzinfo=UTC)


def _make_use_cases(active_subcategories: set[UUID] | None = None) -> tuple[UserProfileUseCases, FakeEventPublisher]:
    events = FakeEventPublisher()
    use_cases = UserProfileUseCases(
        profile_repository=FakeUserProfileRepository(),
        preferences_repository=FakeUserPreferencesRepository(),
        preferred_feature_repository=FakePreferredFeatureRepository(),
        category_catalog=FakeCategoryCatalog(active_subcategories),
        events=events,
        clock=lambda: NOW,
    )
    return use_cases, events


async def test_profile_crud_and_noop_update() -> None:
    """Create, read, update, no-op update, and delete work for a user profile."""
    use_cases, events = _make_use_cases()
    identity_id = uuid4()

    profile = await use_cases.create_profile(
        CreateUserProfileCommand(identity_user_id=identity_id, first_name="Ada", last_name="Lovelace")
    )
    assert profile.identity_user_id == identity_id
    assert len(events.published) == 1

    with pytest.raises(ProfileAlreadyExists):
        await use_cases.create_profile(CreateUserProfileCommand(identity_user_id=identity_id))

    loaded = await use_cases.get_profile(identity_id)
    assert loaded.id == profile.id

    unchanged = await use_cases.update_profile(
        identity_id,
        UpdateUserProfileCommand(first_name="Ada", last_name="Lovelace"),
    )
    assert unchanged.id == profile.id
    assert len(events.published) == 1

    updated = await use_cases.update_profile(identity_id, UpdateUserProfileCommand(first_name="Grace"))
    assert updated.first_name is not None
    assert updated.first_name.value == "Grace"
    assert len(events.published) == 2

    await use_cases.delete_profile(identity_id)
    with pytest.raises(ProfileNotFound):
        await use_cases.get_profile(identity_id)


async def test_preferences_and_preferred_features_flow() -> None:
    """Preferences and preferred features can be created, updated, replaced, and read via personalization."""
    sub_a = uuid4()
    sub_b = uuid4()
    use_cases, events = _make_use_cases({sub_a, sub_b})
    identity_id = uuid4()

    await use_cases.create_profile(CreateUserProfileCommand(identity_user_id=identity_id, first_name="Ada"))
    created_prefs = await use_cases.create_preferences(
        identity_id,
        CreateUserPreferencesCommand(
            preferred_transportation=["train"],
            preferred_accommodation=["hotel"],
        ),
    )
    assert created_prefs.preferences.preferred_transportation is not None
    assert created_prefs.preferences.preferred_transportation.values == ("train",)

    with pytest.raises(PreferencesAlreadyExists):
        await use_cases.create_preferences(identity_id, CreateUserPreferencesCommand())

    updated_prefs = await use_cases.update_preferences(
        identity_id,
        UpdateUserPreferencesCommand(preferred_transportation=["train", "bus"]),
    )
    assert updated_prefs.preferences.preferred_transportation is not None
    assert updated_prefs.preferences.preferred_transportation.values == ("train", "bus")

    feature = await use_cases.add_preferred_feature(identity_id, sub_a)
    assert feature.subcategory_ref.value == sub_a

    with pytest.raises(InvalidSubcategoryReference):
        await use_cases.add_preferred_feature(identity_id, uuid4())

    replaced = await use_cases.replace_preferred_features(identity_id, [sub_b])
    assert [f.subcategory_ref.value for f in replaced] == [sub_b]

    personalization = await use_cases.get_personalization(identity_id)
    assert personalization.preferences is not None
    assert [f.subcategory_ref.value for f in personalization.preferred_features] == [sub_b]

    await use_cases.remove_preferred_feature(identity_id, replaced[0].id)
    personalization_after = await use_cases.get_personalization(identity_id)
    assert personalization_after.preferred_features == []
    assert len(events.published) >= 5
