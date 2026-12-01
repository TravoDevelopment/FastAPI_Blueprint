"""Supported application contracts for other modules."""

from app.modules.discovery.application.use_cases import (
    AreaDiscoveryResult,
    DestinationDiscoveryResult,
    DiscoverAreaCommand,
    DiscoverDestinationsCommand,
    DiscoverFacilitiesCommand,
    DiscoveryUseCases,
)
from app.modules.discovery.domain.value_objects import (
    Coordinates,
    DestinationCandidate,
    FacilityCandidate,
    NearbyFacility,
)

__all__ = [
    "AreaDiscoveryResult",
    "Coordinates",
    "DestinationCandidate",
    "DestinationDiscoveryResult",
    "DiscoverAreaCommand",
    "DiscoverDestinationsCommand",
    "DiscoverFacilitiesCommand",
    "DiscoveryUseCases",
    "FacilityCandidate",
    "NearbyFacility",
]
