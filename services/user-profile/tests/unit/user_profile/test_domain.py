"""Unit tests for user_profile domain value objects, policies, and entities."""

from datetime import UTC, datetime
from uuid import uuid4

import pytest

from app.modules.user_profile.domain.entities import PreferredFeature, UserPreferences, UserProfile
from app.modules.user_profile.domain.exceptions import (
    InvalidAccommodation,
    InvalidProfileName,
    InvalidSubcategoryReference,
    InvalidTransportation,
    PreferredFeatureAlreadySelected,
    ProfileAlreadyExists,
    ProfileOwnershipViolation,
)
from app.modules.user_profile.domain.policies import ensure_profile_ownership
from app.modules.user_profile.domain.value_objects import (
    AccommodationPreference,
    ProfileName,
    SubcategoryReference,
    TransportationPreference,
)

NOW = datetime(2026, 12, 25, 10, 0, tzinfo=UTC)


def test_profile_name_normalizes_whitespace() -> None:
    """ProfileName trims leading/trailing whitespace and collapses internal spaces."""
    name = ProfileName("  Ada   Lovelace  ")
    assert name.value == "Ada Lovelace"


def test_profile_name_rejects_blank_or_too_long() -> None:
    """ProfileName rejects empty strings and names exceeding 100 characters."""
    with pytest.raises(InvalidProfileName):
        ProfileName("   ")
    with pytest.raises(InvalidProfileName):
        ProfileName("a" * 101)


def test_transportation_and_accommodation_validate_and_deduplicate() -> None:
    """TransportationPreference and AccommodationPreference normalize, deduplicate, and reject invalid codes."""
    transport = TransportationPreference([" Train ", "CAR", "train"])
    assert transport.values == ("train", "car")
    with pytest.raises(InvalidTransportation):
        TransportationPreference(["teleport"])

    accommodation = AccommodationPreference([" Hotel ", "camping", "HOTEL"])
    assert accommodation.values == ("hotel", "camping")
    with pytest.raises(InvalidAccommodation):
        AccommodationPreference(["spaceship"])


def test_user_profile_create_and_noop_update() -> None:
    """UserProfile.create records an event and update_details skips events on no-op changes."""
    identity_id = uuid4()
    profile = UserProfile.create(
        identity_user_id=identity_id,
        first_name=ProfileName("Ada"),
        last_name=ProfileName("Lovelace"),
        already_registered=False,
        at=NOW,
    )
    assert len(profile.pull_events()) == 1

    assert profile.update_details(first_name=ProfileName("Ada"), last_name=ProfileName("Lovelace"), at=NOW) is False
    assert profile.pull_events() == []

    assert profile.update_details(first_name=ProfileName("Grace"), last_name=ProfileName("Hopper"), at=NOW) is True
    assert len(profile.pull_events()) == 1


def test_user_profile_duplicate_and_ownership_policies() -> None:
    """Duplicate registration raises ProfileAlreadyExists and wrong actor raises ProfileOwnershipViolation."""
    identity_id = uuid4()
    with pytest.raises(ProfileAlreadyExists):
        UserProfile.create(
            identity_user_id=identity_id,
            first_name=None,
            last_name=None,
            already_registered=True,
            at=NOW,
        )

    profile = UserProfile.create(
        identity_user_id=identity_id,
        first_name=None,
        last_name=None,
        already_registered=False,
        at=NOW,
    )
    with pytest.raises(ProfileOwnershipViolation):
        ensure_profile_ownership(profile, uuid4())


def test_user_preferences_and_preferred_feature_lifecycle() -> None:
    """UserPreferences and PreferredFeature enforce validation, duplicate checks, and ownership."""
    profile_id = uuid4()
    prefs = UserPreferences.create(
        profile_id=profile_id,
        preferred_transportation=TransportationPreference(["train"]),
        preferred_accommodation=AccommodationPreference(["hotel"]),
        at=NOW,
    )
    assert len(prefs.pull_events()) == 1
    assert (
        prefs.update(
            preferred_transportation=TransportationPreference(["train"]),
            preferred_accommodation=AccommodationPreference(["hotel"]),
            at=NOW,
        )
        is False
    )

    sub_ref = SubcategoryReference(uuid4())
    with pytest.raises(InvalidSubcategoryReference):
        PreferredFeature.select(
            preferences_id=prefs.id,
            subcategory_ref=sub_ref,
            is_valid_subcategory=False,
            already_selected=False,
            at=NOW,
        )
    with pytest.raises(PreferredFeatureAlreadySelected):
        PreferredFeature.select(
            preferences_id=prefs.id,
            subcategory_ref=sub_ref,
            is_valid_subcategory=True,
            already_selected=True,
            at=NOW,
        )

    feature = PreferredFeature.select(
        preferences_id=prefs.id,
        subcategory_ref=sub_ref,
        is_valid_subcategory=True,
        already_selected=False,
        at=NOW,
    )
    assert len(feature.pull_events()) == 1

    with pytest.raises(ProfileOwnershipViolation):
        feature.remove(preferences_id=uuid4(), at=NOW)
    feature.remove(preferences_id=prefs.id, at=NOW)
    assert len(feature.pull_events()) == 1
