"""Domain errors for the user_profile module."""

from platform_kit.errors import (
    ConflictError,
    NotFoundError,
    PermissionDeniedError,
    ServiceUnavailableError,
    UnprocessableError,
)


class ProfileAlreadyExists(ConflictError):
    """A profile already exists for this identity user."""

    code = "profile_already_exists"


class ProfileNotFound(NotFoundError):
    """No user profile found."""

    code = "profile_not_found"

    def __init__(self) -> None:
        super().__init__("User profile not found")


class PreferencesAlreadyExists(ConflictError):
    """Preferences already exist for this user profile."""

    code = "preferences_already_exists"


class PreferencesNotFound(NotFoundError):
    """No preferences found for this user profile."""

    code = "preferences_not_found"

    def __init__(self) -> None:
        super().__init__("User preferences not found")


class InvalidProfileName(UnprocessableError):
    """Profile name is empty or exceeds 100 characters."""

    code = "invalid_profile_name"


class InvalidTransportation(UnprocessableError):
    """One or more transportation preferences are unsupported."""

    code = "invalid_transportation"


class InvalidAccommodation(UnprocessableError):
    """One or more accommodation preferences are unsupported."""

    code = "invalid_accommodation"


class InvalidSubcategoryReference(UnprocessableError):
    """Subcategory reference is not an active Data Acquisition subcategory."""

    code = "invalid_subcategory_reference"


class PreferredFeatureAlreadySelected(ConflictError):
    """The subcategory is already selected in these preferences."""

    code = "preferred_feature_already_selected"


class PreferredFeatureNotFound(NotFoundError):
    """No preferred feature with this id."""

    code = "preferred_feature_not_found"

    def __init__(self) -> None:
        super().__init__("Preferred feature not found")


class ProfileOwnershipViolation(PermissionDeniedError):
    """Caller does not own this profile or its resources."""

    code = "profile_ownership_violation"


class CategoryCatalogUnavailable(ServiceUnavailableError):
    """Data Acquisition category catalog could not be reached."""

    code = "category_catalog_unavailable"
