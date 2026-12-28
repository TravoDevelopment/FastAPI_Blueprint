"""Domain errors for the favorite_places module."""

from platform_kit.errors import (
    ConflictError,
    NotFoundError,
    PermissionDeniedError,
    ServiceUnavailableError,
    UnprocessableError,
)


class FavoritePlaceNotFound(NotFoundError):
    """No favorite place with this id."""

    code = "favorite_place_not_found"

    def __init__(self) -> None:
        super().__init__("Favorite place not found")


class InvalidPlaceType(UnprocessableError):
    """Place type must be 'destination' or 'facility'."""

    code = "invalid_place_type"


class InvalidPlaceReference(UnprocessableError):
    """Place reference is invalid."""

    code = "invalid_place_reference"


class PlaceReferenceNotFound(NotFoundError):
    """Referenced destination or facility was not found in Data Acquisition."""

    code = "place_reference_not_found"


class FavoritePlaceAlreadyExists(ConflictError):
    """This place is already saved as a favorite for this profile."""

    code = "favorite_place_already_exists"


class ProfileNotFound(NotFoundError):
    """Caller does not have a user profile."""

    code = "profile_not_found"

    def __init__(self) -> None:
        super().__init__("User profile not found")


class ProfileOwnershipViolation(PermissionDeniedError):
    """Caller does not own this favorite place."""

    code = "profile_ownership_violation"


class FavoritePlaceLimitExceeded(ConflictError):
    """Profile has reached the maximum allowed number of favorite places."""

    code = "favorite_place_limit_exceeded"


class PlaceCatalogUnavailable(ServiceUnavailableError):
    """Data Acquisition place catalog could not be reached."""

    code = "place_catalog_unavailable"
