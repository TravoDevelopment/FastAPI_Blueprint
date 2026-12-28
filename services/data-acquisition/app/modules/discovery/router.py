"""Admin endpoints for unverified Discovery previews."""

from typing import Annotated

from dependency_injector.wiring import Provide, inject
from fastapi import APIRouter, Depends, Query
from platform_kit.access import require_access

from app.core.security import rate_limit
from app.modules.discovery.application.use_cases import (
    DiscoverAreaCommand,
    DiscoverDestinationsCommand,
    DiscoverFacilitiesCommand,
    DiscoveryUseCases,
)
from app.modules.discovery.domain.value_objects import Coordinates
from app.modules.discovery.schemas import (
    AreaDiscoveryRequest,
    AreaDiscoveryResponse,
    DestinationDiscoveryRequest,
    DestinationDiscoveryResponse,
    FacilityDiscoveryRequest,
    FacilityDiscoveryResponse,
    GnDivisionGroupListResponse,
    GnDivisionGroupResponse,
    GNSuggestionListResponse,
    GNSuggestionResponse,
    NearbyFacilityResponse,
)

router = APIRouter(prefix="/discovery", tags=["discovery"], dependencies=[require_access()])

READ_LIMIT = [rate_limit("120/minute")]
WRITE_LIMIT = [rate_limit("60/minute")]
DiscoveryUseCasesDep = Annotated[DiscoveryUseCases, Depends(Provide["discovery.use_cases"])]


@router.get(
    "/gn-divisions",
    response_model=GNSuggestionListResponse,
    operation_id="searchGnDivisions",
    summary="Search GN Divisions",
    dependencies=READ_LIMIT,
)
@inject
async def search_gn_divisions(
    use_cases: DiscoveryUseCasesDep,
    q: Annotated[str, Query(min_length=1, max_length=100)],
    limit: Annotated[int, Query(ge=1, le=50)] = 15,
) -> GNSuggestionListResponse:
    """Suggest Sri Lanka GN divisions matching a name or code."""
    results = await use_cases.search_gn_divisions(q, limit=limit)
    return GNSuggestionListResponse(results=[GNSuggestionResponse.from_suggestion(item) for item in results])


@router.get(
    "/gn-division-groups",
    response_model=GnDivisionGroupListResponse,
    operation_id="listGnDivisionGroups",
    summary="List GN Division Groups",
    dependencies=READ_LIMIT,
)
@inject
async def list_gn_division_groups(use_cases: DiscoveryUseCasesDep) -> GnDivisionGroupListResponse:
    """List grouped Sri Lanka GN divisions stored in the database for bulk scheduling."""
    groups, total_divisions = await use_cases.list_gn_division_groups()
    return GnDivisionGroupListResponse(
        groups=[GnDivisionGroupResponse.from_summary(group) for group in groups],
        total_divisions=total_divisions,
    )


@router.post(
    "/destinations",
    response_model=DestinationDiscoveryResponse,
    operation_id="discoverDestinations",
    summary="Discover Destinations",
    dependencies=WRITE_LIMIT,
)
@inject
async def discover_destinations(
    body: DestinationDiscoveryRequest,
    use_cases: DiscoveryUseCasesDep,
) -> DestinationDiscoveryResponse:
    """Preview destination candidates inside the selected GN division, optionally persisting them."""
    result = await use_cases.discover_destinations(
        DiscoverDestinationsCommand(
            gn_identifier=body.gn_identifier,
            category_codes=tuple(body.category_codes),
            persist=body.persist,
        )
    )
    return DestinationDiscoveryResponse.from_result(result)


@router.post(
    "/facilities",
    response_model=FacilityDiscoveryResponse,
    operation_id="discoverFacilities",
    summary="Discover Facilities",
    dependencies=WRITE_LIMIT,
)
@inject
async def discover_facilities(
    body: FacilityDiscoveryRequest,
    use_cases: DiscoveryUseCasesDep,
) -> FacilityDiscoveryResponse:
    """Preview facilities within a straight-line radius of the supplied coordinates."""
    result = await use_cases.discover_facilities(
        DiscoverFacilitiesCommand(
            center=Coordinates(latitude=body.latitude, longitude=body.longitude),
            radius_meters=body.radius_meters,
            category_codes=tuple(body.category_codes),
        )
    )
    return FacilityDiscoveryResponse(facilities=[NearbyFacilityResponse.from_nearby(nearby) for nearby in result])


@router.post(
    "/area",
    response_model=AreaDiscoveryResponse,
    operation_id="discoverArea",
    summary="Discover Area",
    dependencies=WRITE_LIMIT,
)
@inject
async def discover_area(body: AreaDiscoveryRequest, use_cases: DiscoveryUseCasesDep) -> AreaDiscoveryResponse:
    """Preview destinations in a GN division and facilities near each destination."""
    result = await use_cases.discover_area(
        DiscoverAreaCommand(
            gn_identifier=body.gn_identifier,
            destination_category_codes=tuple(body.destination_category_codes),
            facility_category_codes=tuple(body.facility_category_codes),
            radius_meters=body.radius_meters,
            persist=body.persist,
        )
    )
    return AreaDiscoveryResponse.from_result(result)
