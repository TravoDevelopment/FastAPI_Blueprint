"""
USE CASES: the STEPS of each discovery preview. No screening rules here (they live in policies.py).

A use case receives plain values (commands) and returns domain results, never HTTP objects.
Its dependencies are injected by container.py, so unit tests pass in-memory fakes or mocks.
"""

from dataclasses import dataclass, replace

from app.modules.discovery.application.ports import (
    DestinationSearchProvider,
    FacilitySearchProvider,
    GeographicValidator,
    GNBoundaryProvider,
    RegistryGateway,
)
from app.modules.discovery.domain.exceptions import (
    CandidateOutsideBoundary,
    FacilityOutsideRadius,
    InsufficientSourceEvidence,
)
from app.modules.discovery.domain.policies import (
    ensure_has_source_evidence,
    ensure_valid_category_codes,
    ensure_within_boundary,
    ensure_within_radius,
    normalize_name,
    valid_source_urls,
)
from app.modules.discovery.domain.value_objects import (
    DESTINATION_CATEGORY_CODES,
    FACILITY_CATEGORY_CODES,
    Coordinates,
    DestinationCandidate,
    GNSelection,
    GNSuggestion,
    NearbyFacility,
    SearchRadius,
)

MAX_AREA_DESTINATIONS = 20


@dataclass(frozen=True, slots=True)
class DiscoverDestinationsCommand:
    """Input of `discover_destinations`."""

    gn_identifier: str
    category_codes: tuple[str, ...] = ()
    persist: bool = False


@dataclass(frozen=True, slots=True)
class DestinationDiscoveryResult:
    """Screened, unverified destination candidates and rejected count."""

    candidates: tuple[DestinationCandidate, ...]
    rejected_count: int
    persisted: bool = False


@dataclass(frozen=True, slots=True)
class DiscoverFacilitiesCommand:
    """Input of `discover_facilities`."""

    center: Coordinates
    radius_meters: int = 1000
    category_codes: tuple[str, ...] = ()
    place_name: str | None = None


@dataclass(frozen=True, slots=True)
class DiscoverAreaCommand:
    """Input of `discover_area`."""

    gn_identifier: str
    destination_category_codes: tuple[str, ...] = ()
    facility_category_codes: tuple[str, ...] = ()
    radius_meters: int = 1000
    persist: bool = False


@dataclass(frozen=True, slots=True)
class AreaDiscoveryResult:
    """Screened destinations and aligned nearby facilities per destination."""

    destinations: DestinationDiscoveryResult
    nearby_by_destination: tuple[tuple[NearbyFacility, ...], ...]
    persisted: bool = False


class DiscoveryUseCases:
    def __init__(
        self,
        boundary_provider: GNBoundaryProvider,
        destination_provider: DestinationSearchProvider,
        facility_provider: FacilitySearchProvider,
        geography: GeographicValidator,
        registry_gateway: RegistryGateway | None = None,
    ) -> None:
        self.boundary_provider = boundary_provider
        self.destination_provider = destination_provider
        self.facility_provider = facility_provider
        self.geography = geography
        self.registry_gateway = registry_gateway

    async def search_gn_divisions(self, query: str, *, limit: int = 15) -> list[GNSuggestion]:
        return await self.boundary_provider.search_divisions(query, limit=limit)

    async def discover_destinations(self, command: DiscoverDestinationsCommand) -> DestinationDiscoveryResult:
        selection = GNSelection(command.gn_identifier)
        categories = ensure_valid_category_codes(
            command.category_codes, allowed=DESTINATION_CATEGORY_CODES, kind="destination"
        )
        boundary = await self.boundary_provider.get_boundary(selection)
        found = await self.destination_provider.search(boundary=boundary, category_codes=categories)

        accepted: list[DestinationCandidate] = []
        seen: set[tuple[str, float, float]] = set()
        for candidate in found:
            key = (normalize_name(candidate.name), candidate.coordinates.latitude, candidate.coordinates.longitude)
            if key in seen:
                continue
            try:
                ensure_has_source_evidence(candidate.source_urls)
                ensure_within_boundary(inside=self.geography.contains(boundary, candidate.coordinates))
            except (InsufficientSourceEvidence, CandidateOutsideBoundary):
                continue
            seen.add(key)
            accepted.append(replace(candidate, source_urls=valid_source_urls(candidate.source_urls)))

        persisted = False
        if command.persist and self.registry_gateway is not None:
            for candidate in accepted:
                await self.registry_gateway.register_destination(candidate, gn_identifier=selection.identifier)
            persisted = True

        return DestinationDiscoveryResult(
            candidates=tuple(accepted),
            rejected_count=len(found) - len(accepted),
            persisted=persisted,
        )

    async def discover_facilities(self, command: DiscoverFacilitiesCommand) -> tuple[NearbyFacility, ...]:
        radius = SearchRadius(command.radius_meters)
        categories = ensure_valid_category_codes(
            command.category_codes, allowed=FACILITY_CATEGORY_CODES, kind="facility"
        )
        found = await self.facility_provider.search(
            place_name=command.place_name,
            center=command.center,
            radius=radius,
            categories=categories,
        )

        accepted: list[NearbyFacility] = []
        for facility in found:
            try:
                ensure_has_source_evidence(facility.source_urls)
                distance = self.geography.distance_meters(command.center, facility.coordinates)
                ensure_within_radius(distance_meters=distance, radius=radius)
            except (InsufficientSourceEvidence, FacilityOutsideRadius):
                continue
            accepted.append(
                NearbyFacility(replace(facility, source_urls=valid_source_urls(facility.source_urls)), distance)
            )
        return tuple(accepted)

    async def discover_area(self, command: DiscoverAreaCommand) -> AreaDiscoveryResult:
        radius = SearchRadius(command.radius_meters)
        dest_categories = ensure_valid_category_codes(
            command.destination_category_codes, allowed=DESTINATION_CATEGORY_CODES, kind="destination"
        )
        fac_categories = ensure_valid_category_codes(
            command.facility_category_codes, allowed=FACILITY_CATEGORY_CODES, kind="facility"
        )
        destination_result = await self.discover_destinations(
            DiscoverDestinationsCommand(
                gn_identifier=command.gn_identifier,
                category_codes=dest_categories,
                persist=False,
            )
        )
        candidates = destination_result.candidates[:MAX_AREA_DESTINATIONS]
        nearby: list[tuple[NearbyFacility, ...]] = []
        for destination in candidates:
            facilities = await self.discover_facilities(
                DiscoverFacilitiesCommand(
                    center=destination.coordinates,
                    radius_meters=radius.meters,
                    category_codes=fac_categories,
                    place_name=destination.name,
                )
            )
            nearby.append(facilities)

        persisted = False
        if command.persist and self.registry_gateway is not None:
            gn_id = GNSelection(command.gn_identifier).identifier
            for destination, facilities in zip(candidates, nearby, strict=True):
                dest_id = await self.registry_gateway.register_destination(destination, gn_identifier=gn_id)
                for item in facilities:
                    await self.registry_gateway.register_facility(destination_id=dest_id, nearby=item)
            persisted = True

        truncated_count = len(destination_result.candidates) - len(candidates)
        return AreaDiscoveryResult(
            destinations=DestinationDiscoveryResult(
                candidates=candidates,
                rejected_count=destination_result.rejected_count + truncated_count,
                persisted=persisted,
            ),
            nearby_by_destination=tuple(nearby),
            persisted=persisted,
        )
