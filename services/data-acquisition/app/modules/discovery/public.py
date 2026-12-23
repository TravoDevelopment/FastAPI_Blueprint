"""Supported application contracts for other modules."""

from app.modules.discovery.application.ports import GnDivisionGroupSummary
from app.modules.discovery.application.use_cases import (
    AreaDiscoveryResult,
    DestinationDiscoveryResult,
    DiscoverAreaCommand,
    DiscoverDestinationsCommand,
    DiscoverFacilitiesCommand,
    DiscoveryUseCases,
)
from app.modules.discovery.domain.exceptions import (
    DiscoveryProviderUnavailable,
    InvalidCategoryCode,
    InvalidCoordinates,
    InvalidSearchRadius,
)
from app.modules.discovery.domain.value_objects import (
    FACILITY_CATEGORY_CODES,
    Coordinates,
    DestinationCandidate,
    FacilityCandidate,
    NearbyFacility,
)

__all__ = [
    "AreaDiscoveryResult",
    "Coordinates",
    "DiscoveryProviderUnavailable",
    "FACILITY_CATEGORY_CODES",
    "DestinationCandidate",
    "DestinationDiscoveryResult",
    "DiscoverAreaCommand",
    "DiscoverDestinationsCommand",
    "DiscoverFacilitiesCommand",
    "DiscoveryUseCases",
    "FacilityCandidate",
    "GnDivisionGroupSummary",
    "InvalidCategoryCode",
    "InvalidCoordinates",
    "InvalidSearchRadius",
    "NearbyFacility",
]
