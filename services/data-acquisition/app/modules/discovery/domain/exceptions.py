"""Discovery errors mapped by the shared error handlers."""

from platform_kit.errors import ConflictError, NotFoundError, ServiceUnavailableError, UnprocessableError


class InvalidCoordinates(UnprocessableError):
    code = "invalid_coordinates"


class InvalidSearchRadius(UnprocessableError):
    code = "invalid_search_radius"


class InvalidGNIdentifier(UnprocessableError):
    code = "invalid_gn_identifier"


class InvalidCategoryCode(UnprocessableError):
    """One or more category codes are not in the supported catalog."""

    code = "invalid_category_code"


class CandidateOutsideBoundary(ConflictError):
    """Candidate coordinates fall outside the requested GN boundary."""

    code = "candidate_outside_boundary"


class FacilityOutsideRadius(ConflictError):
    """Facility distance exceeds the configured search radius."""

    code = "facility_outside_radius"


class InsufficientSourceEvidence(ConflictError):
    """Candidate has no valid HTTP(S) source evidence."""

    code = "insufficient_source_evidence"


class GNBoundaryNotFound(NotFoundError):
    code = "gn_boundary_not_found"


class DiscoveryProviderUnavailable(ServiceUnavailableError):
    code = "discovery_provider_unavailable"
