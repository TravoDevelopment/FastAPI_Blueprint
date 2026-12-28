"""Business rules and policies for the user_profile module."""

from typing import TYPE_CHECKING, Any
from uuid import UUID

from app.modules.user_profile.domain.exceptions import (
    InvalidSubcategoryReference,
    PreferredFeatureAlreadySelected,
    ProfileAlreadyExists,
    ProfileOwnershipViolation,
)
from app.modules.user_profile.domain.value_objects import (
    AccommodationPreference,
    SubcategoryReference,
    TransportationPreference,
)

if TYPE_CHECKING:
    from app.modules.user_profile.domain.entities import PreferredFeature, UserProfile


def ensure_identity_user_is_not_registered(identity_user_id: UUID, *, exists: bool) -> None:
    """Ensure an identity user does not already have a profile."""
    if exists:
        raise ProfileAlreadyExists(f"Profile already exists for identity user {identity_user_id}")


def ensure_profile_ownership(profile: "UserProfile", actor_identity_id: UUID) -> None:
    """Ensure the acting identity owns the profile."""
    if profile.identity_user_id != actor_identity_id:
        raise ProfileOwnershipViolation("You do not own this profile")


def ensure_subcategory_is_valid(subcategory_ref: SubcategoryReference, *, is_active: bool) -> None:
    """Ensure the referenced subcategory is active in Data Acquisition."""
    if not is_active:
        raise InvalidSubcategoryReference(f"Subcategory {subcategory_ref.value} is not active or does not exist")


def ensure_feature_is_not_duplicated(
    preferences_id: UUID, subcategory_ref: SubcategoryReference, *, exists: bool
) -> None:
    """Ensure the subcategory is not already selected for these preferences."""
    if exists:
        raise PreferredFeatureAlreadySelected(
            f"Subcategory {subcategory_ref.value} is already selected for preferences {preferences_id}"
        )


def ensure_feature_belongs_to_preferences(feature: "PreferredFeature", preferences_id: UUID) -> None:
    """Ensure the preferred feature belongs to the caller's preferences."""
    if feature.preferences_id != preferences_id:
        raise ProfileOwnershipViolation("Preferred feature does not belong to this profile's preferences")


def validate_preference_values(
    *,
    preferred_transportation: list[str] | tuple[str, ...] | None = None,
    preferred_accommodation: list[str] | tuple[str, ...] | None = None,
) -> tuple[
    TransportationPreference | None,
    AccommodationPreference | None,
]:
    """Validate and convert raw preference values into domain value objects."""
    transportation = (
        TransportationPreference(preferred_transportation) if preferred_transportation is not None else None
    )
    accommodation = AccommodationPreference(preferred_accommodation) if preferred_accommodation is not None else None
    return transportation, accommodation


def check_for_same(entity: Any, **proposed: Any) -> bool:
    """Return True when all proposed attribute values match the entity's current values."""
    return all(getattr(entity, key) == value for key, value in proposed.items())
