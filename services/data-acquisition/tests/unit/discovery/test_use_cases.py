from dataclasses import replace
from unittest.mock import MagicMock, call, create_autospec

import pytest

from app.modules.discovery.application.ports import (
    DestinationSearchProvider,
    FacilitySearchProvider,
    GeographicValidator,
    GNBoundaryProvider,
)
from app.modules.discovery.application.use_cases import (
    MAX_AREA_DESTINATIONS,
    DestinationDiscoveryResult,
    DiscoverAreaCommand,
    DiscoverDestinationsCommand,
    DiscoverFacilitiesCommand,
    DiscoveryUseCases,
)
from app.modules.discovery.domain.exceptions import InvalidCategoryCode, InvalidSearchRadius
from app.modules.discovery.domain.value_objects import (
    Coordinates,
    DestinationCandidate,
    FacilityCandidate,
    GNBoundary,
    GNSelection,
    NearbyFacility,
    SearchRadius,
)

DESTINATION = DestinationCandidate(
    name="Cedar Trail",
    coordinates=Coordinates(6.9, 79.9),
    category_codes=("HIKING_TREKKING",),
    description={"overview": "A trail through the woods"},
    source_urls=("https://example.org/trail",),
)
FACILITY = FacilityCandidate(
    name="Trail Parking",
    coordinates=Coordinates(6.901, 79.9),
    category_codes=("PARKING_FACILITIES",),
    details="Parking at the trailhead",
    source_urls=("https://example.org/parking",),
)


def _make_use_cases() -> tuple[
    DiscoveryUseCases,
    MagicMock,
    MagicMock,
    MagicMock,
    MagicMock,
]:
    boundary_provider = create_autospec(GNBoundaryProvider, instance=True, spec_set=True)
    destination_provider = create_autospec(DestinationSearchProvider, instance=True, spec_set=True)
    facility_provider = create_autospec(FacilitySearchProvider, instance=True, spec_set=True)
    geography = create_autospec(GeographicValidator, instance=True, spec_set=True)
    use_cases = DiscoveryUseCases(boundary_provider, destination_provider, facility_provider, geography)
    return use_cases, boundary_provider, destination_provider, facility_provider, geography


async def test_destination_discovery_filters_and_deduplicates_candidates() -> None:
    """Keep only sourced candidates in the GN boundary, deduplicated by normalized name and coordinates."""
    use_cases, boundary_provider, destination_provider, _, geography = _make_use_cases()
    boundary = GNBoundary("GN-42", '{"type":"Polygon","coordinates":[]}')
    boundary_provider.get_boundary.return_value = boundary
    outside = replace(DESTINATION, coordinates=Coordinates(7, 80))
    same_name_elsewhere = replace(DESTINATION, coordinates=Coordinates(6.91, 79.91))
    different_name_here = replace(DESTINATION, name="Pine Trail")
    destination_provider.search.return_value = [
        replace(DESTINATION, source_urls=()),
        replace(DESTINATION, source_urls=("/not-absolute", *DESTINATION.source_urls)),
        replace(DESTINATION, name="  CEDAR\ttrail  "),
        outside,
        replace(DESTINATION, name="Uncited", source_urls=("ftp://example.org/trail", "https:///missing-host")),
        same_name_elsewhere,
        different_name_here,
    ]
    geography.contains.side_effect = lambda _boundary, coordinates: coordinates != outside.coordinates

    result = await use_cases.discover_destinations(DiscoverDestinationsCommand("  GN-42  ", ("HIKING_TREKKING",)))

    assert result.candidates == (DESTINATION, same_name_elsewhere, different_name_here)
    assert result.rejected_count == 4
    boundary_provider.get_boundary.assert_awaited_once_with(GNSelection("GN-42"))
    destination_provider.search.assert_awaited_once_with(boundary=boundary, category_codes=("HIKING_TREKKING",))
    geography.contains.assert_any_call(boundary, outside.coordinates)


async def test_facility_discovery_independently_checks_the_inclusive_radius() -> None:
    """A search provider may return out-of-range or unsourced results; only independently checked hits survive."""
    use_cases, _, _, facility_provider, geography = _make_use_cases()
    center = DESTINATION.coordinates
    on_limit = replace(FACILITY, name="Visitor Parking", coordinates=Coordinates(6.902, 79.9))
    too_far = replace(FACILITY, name="Town Parking", coordinates=Coordinates(6.903, 79.9))
    unsourced = replace(FACILITY, name="Uncited Parking", coordinates=Coordinates(6.904, 79.9), source_urls=())
    facility_provider.search.return_value = [FACILITY, on_limit, too_far, unsourced]
    distances = {
        x.coordinates: distance
        for x, distance in zip([FACILITY, on_limit, too_far, unsourced], [999, 1000, 1001, 20], strict=True)
    }
    geography.distance_meters.side_effect = lambda _start, end: distances[end]

    result = await use_cases.discover_facilities(
        DiscoverFacilitiesCommand(center=center, category_codes=("PARKING_FACILITIES",))
    )

    assert result == (NearbyFacility(FACILITY, 999), NearbyFacility(on_limit, 1_000))
    facility_provider.search.assert_awaited_once_with(
        place_name=None, center=center, radius=SearchRadius(1_000), categories=("PARKING_FACILITIES",)
    )
    geography.distance_meters.assert_any_call(center, too_far.coordinates)


async def test_facility_discovery_forwards_place_name_to_provider() -> None:
    """A named destination search forwards its place name to the facility provider."""
    use_cases, _, _, facility_provider, geography = _make_use_cases()
    facility_provider.search.return_value = [FACILITY]
    geography.distance_meters.return_value = 120

    result = await use_cases.discover_facilities(
        DiscoverFacilitiesCommand(
            center=DESTINATION.coordinates,
            category_codes=("PARKING_FACILITIES",),
            place_name=DESTINATION.name,
        )
    )

    assert result == (NearbyFacility(FACILITY, 120),)
    facility_provider.search.assert_awaited_once_with(
        place_name=DESTINATION.name,
        center=DESTINATION.coordinates,
        radius=SearchRadius(1_000),
        categories=("PARKING_FACILITIES",),
    )


async def test_facility_discovery_validates_radius_before_search() -> None:
    """An invalid radius is rejected without contacting the facility provider."""
    use_cases, _, _, facility_provider, _ = _make_use_cases()

    with pytest.raises(InvalidSearchRadius):
        await use_cases.discover_facilities(DiscoverFacilitiesCommand(center=DESTINATION.coordinates, radius_meters=0))

    facility_provider.search.assert_not_awaited()


async def test_area_discovery_keeps_facility_buckets_in_destination_order() -> None:
    """Forward GN and category selections and keep empty facility buckets aligned with their destination."""
    use_cases, boundary_provider, destination_provider, facility_provider, geography = _make_use_cases()
    boundary = GNBoundary("GN-42", '{"type":"Polygon","coordinates":[]}')
    second = replace(DESTINATION, coordinates=Coordinates(6.92, 79.92))
    boundary_provider.get_boundary.return_value = boundary
    destination_provider.search.return_value = [DESTINATION, second]
    geography.contains.return_value = True
    facility_provider.search.side_effect = [[], [FACILITY]]
    geography.distance_meters.return_value = 120

    result = await use_cases.discover_area(
        DiscoverAreaCommand("GN-42", ("HIKING_TREKKING",), ("PARKING_FACILITIES",), radius_meters=250)
    )

    assert result.destinations == DestinationDiscoveryResult((DESTINATION, second), rejected_count=0)
    assert result.nearby_by_destination == ((), (NearbyFacility(FACILITY, 120),))
    destination_provider.search.assert_awaited_once_with(boundary=boundary, category_codes=("HIKING_TREKKING",))
    assert facility_provider.search.await_args_list == [
        call(
            place_name=DESTINATION.name,
            center=DESTINATION.coordinates,
            radius=SearchRadius(250),
            categories=("PARKING_FACILITIES",),
        ),
        call(
            place_name=second.name,
            center=second.coordinates,
            radius=SearchRadius(250),
            categories=("PARKING_FACILITIES",),
        ),
    ]


async def test_area_discovery_rejects_invalid_radius_before_destination_search() -> None:
    """Validate the radius even when the GN area would contain no destination candidates."""
    use_cases, boundary_provider, destination_provider, facility_provider, _ = _make_use_cases()

    with pytest.raises(InvalidSearchRadius):
        await use_cases.discover_area(DiscoverAreaCommand("GN-42", radius_meters=0))

    boundary_provider.get_boundary.assert_not_awaited()
    destination_provider.search.assert_not_awaited()
    facility_provider.search.assert_not_awaited()


async def test_area_discovery_bounds_facility_fan_out_and_preserves_alignment() -> None:
    """Only the configured maximum gets facility searches; omitted destinations count as rejected."""
    use_cases, boundary_provider, destination_provider, facility_provider, geography = _make_use_cases()
    boundary = GNBoundary("GN-42", '{"type":"Polygon","coordinates":[]}')
    candidates = tuple(
        replace(DESTINATION, coordinates=Coordinates(6.9 + i / 10_000, 79.9)) for i in range(MAX_AREA_DESTINATIONS + 2)
    )
    boundary_provider.get_boundary.return_value = boundary
    destination_provider.search.return_value = list(candidates)
    geography.contains.return_value = True
    facility_provider.search.return_value = []

    result = await use_cases.discover_area(DiscoverAreaCommand("GN-42"))

    retained = candidates[:MAX_AREA_DESTINATIONS]
    assert result.destinations.candidates == retained
    assert result.destinations.rejected_count == 2
    assert result.nearby_by_destination == ((),) * MAX_AREA_DESTINATIONS
    assert facility_provider.search.await_args_list == [
        call(place_name=x.name, center=x.coordinates, radius=SearchRadius(1_000), categories=()) for x in retained
    ]


async def test_discovery_rejects_unknown_category_codes() -> None:
    """Category codes outside the fixed catalog are rejected before external provider calls."""
    use_cases, boundary_provider, _, facility_provider, _ = _make_use_cases()

    with pytest.raises(InvalidCategoryCode):
        await use_cases.discover_destinations(DiscoverDestinationsCommand("GN-42", ("UNKNOWN_CAT",)))
    with pytest.raises(InvalidCategoryCode):
        await use_cases.discover_facilities(
            DiscoverFacilitiesCommand(center=DESTINATION.coordinates, category_codes=("UNKNOWN_FAC",))
        )

    boundary_provider.get_boundary.assert_not_awaited()
    facility_provider.search.assert_not_awaited()


async def test_area_discovery_persists_idempotently_via_registry_gateway() -> None:
    """Repeating area discovery with persist=True does not create duplicate destinations, facilities, or links."""
    from uuid import uuid4

    from app.modules.discovery.infrastructure.source_registry_gateway import SourceRegistryGateway
    from app.modules.source_registry.public import CategoryType, SourceRegistryUseCases
    from tests.unit.source_registry.fakes import FakeEventPublisher, FakeSourceRegistryRepository

    repo = FakeSourceRegistryRepository()
    dest_cat_id = uuid4()
    fac_cat_id = uuid4()
    repo.categories[dest_cat_id] = CategoryType.DESTINATION
    repo.categories[fac_cat_id] = CategoryType.FACILITY
    repo.category_codes["HIKING_TREKKING"] = (dest_cat_id, CategoryType.DESTINATION)
    repo.category_codes["PARKING_FACILITIES"] = (fac_cat_id, CategoryType.FACILITY)

    registry_use_cases = SourceRegistryUseCases(repository=repo, events=FakeEventPublisher())
    gateway = SourceRegistryGateway(registry_use_cases)

    _, boundary_provider, destination_provider, facility_provider, geography = _make_use_cases()
    use_cases = DiscoveryUseCases(
        boundary_provider, destination_provider, facility_provider, geography, registry_gateway=gateway
    )
    boundary = GNBoundary("GN-42", '{"type":"Polygon","coordinates":[]}')
    boundary_provider.get_boundary.return_value = boundary
    destination_provider.search.return_value = [DESTINATION]
    geography.contains.return_value = True
    facility_provider.search.return_value = [FACILITY]
    geography.distance_meters.return_value = 120.0

    first = await use_cases.discover_area(
        DiscoverAreaCommand("GN-42", ("HIKING_TREKKING",), ("PARKING_FACILITIES",), persist=True)
    )
    second = await use_cases.discover_area(
        DiscoverAreaCommand("GN-42", ("HIKING_TREKKING",), ("PARKING_FACILITIES",), persist=True)
    )

    assert first.persisted is True
    assert second.persisted is True
    assert len(repo.destinations) == 1
    assert len(repo.facilities) == 1
    assert len(repo.links) == 1
    assert len(repo.source_references) == 2
