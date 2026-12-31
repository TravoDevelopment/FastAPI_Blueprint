"""
ROUTER (HTTP endpoints): the thin layer between HTTP and the use cases. No business rules here.

For every request:
    1. `require_access()` (on the router) checks the route's `operation_id` against
       config/access-control.json: 401 if not signed in, 403 if not granted. Never check roles here.
    2. `rate_limit(...)` limits calls per client; the schema validates the JSON.
    3. ONE use-case method is called with plain values.
    4. The result is turned into a response schema.

To add an endpoint: copy a function below, give it a NEW camelCase `operation_id` (never rename one
later), then grant that operation_id to roles in config/access-control.json.
"""

from dataclasses import replace
from typing import Annotated, Any
from uuid import UUID

from dependency_injector.wiring import Provide, inject
from fastapi import APIRouter, Depends, Query, Request, Response, status
from platform_kit.access import require_access
from platform_kit.http.pagination import PageInfo, Pagination
from platform_kit.http.problems import PROBLEM_JSON

from app.core.security import rate_limit
from app.modules.auth.dependencies import CurrentUserDep
from app.modules.source_registry.application.use_cases import (
    AddSourceReferenceCommand,
    CreateCategoryCommand,
    LinkFacilityCommand,
    RegisterDestinationCommand,
    RegisterFacilityCommand,
    RegisterSourceCommand,
    SourceRegistryUseCases,
    UpdateSourceCommand,
)
from app.modules.source_registry.domain.value_objects import CategoryType, RecordStatus
from app.modules.source_registry.schemas import (
    AutoApprovalRequest,
    AutoApprovalResponse,
    CategoryCreate,
    CategoryList,
    CategoryResponse,
    DestinationCreate,
    DestinationFacilityList,
    DestinationFacilityResponse,
    DestinationList,
    DestinationResponse,
    FacilityCategorySnapshotItem,
    FacilityCategorySnapshotList,
    FacilityCreate,
    FacilityList,
    FacilityResponse,
    LinkedFacilityResponse,
    LinkFacilityRequest,
    ReindexAcceptedResponse,
    SourceCreate,
    SourceList,
    SourceReferenceCreate,
    SourceReferenceList,
    SourceReferenceResponse,
    SourceResponse,
    SourceUpdate,
)

# Mounted under /v1 in app/api.py, so these routes are /v1/sources/... and /v1/source-registry/...
router = APIRouter(prefix="/sources", tags=["sources"], dependencies=[require_access()])
registry_router = APIRouter(prefix="/source-registry", tags=["source-registry"], dependencies=[require_access()])

READ_LIMIT = [rate_limit("200/minute")]
WRITE_LIMIT = [rate_limit("60/minute")]
USE_CASES = "source_registry.use_cases"  # built by container.py


def _problem(description: str, *, validation: bool = False) -> dict[str, Any]:
    properties: dict[str, Any] = {
        field: {"type": "string"} for field in ("type", "title", "detail", "instance", "code")
    }
    properties["status"] = {"type": "integer"}
    properties["request_id"] = {"type": ["string", "null"]}
    required = list(properties)
    if validation:
        properties["errors"] = {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {field: {"type": "string"} for field in ("field", "message", "type")},
                "required": ["field", "message", "type"],
            },
        }
    return {
        "description": description,
        "content": {PROBLEM_JSON: {"schema": {"type": "object", "properties": properties, "required": required}}},
    }


COMMON_ERRORS: dict[int | str, dict[str, Any]] = {
    401: _problem("Missing or invalid bearer token"),
    403: _problem("The caller lacks the operation grant"),
    422: _problem("Invalid request or source details", validation=True),
    429: _problem("Too many requests"),
}
SOURCE_ERRORS: dict[int | str, dict[str, Any]] = {**COMMON_ERRORS, 404: _problem("Source not found")}


@router.post(
    "/",
    status_code=status.HTTP_201_CREATED,
    response_model=SourceResponse,
    operation_id="registerSource",
    summary="Register Source",
    responses={
        **COMMON_ERRORS,
        201: {"headers": {"Location": {"description": "URI of the new source", "schema": {"type": "string"}}}},
        409: _problem("Source name already exists"),
    },
    dependencies=WRITE_LIMIT,
)
@inject
async def register_source(
    body: SourceCreate,
    request: Request,
    response: Response,
    current_user: CurrentUserDep,
    use_cases: SourceRegistryUseCases = Depends(Provide[USE_CASES]),
) -> SourceResponse:
    source = await use_cases.register(
        RegisterSourceCommand(
            name=body.name,
            description=body.description,
            source_urls=body.source_urls,
            created_by=current_user.user_id,
        )
    )
    response.headers["Location"] = f"{request.url.path.rstrip('/')}/{source.id}"
    return SourceResponse.from_entity(source)


@router.get(
    "/",
    response_model=SourceList,
    operation_id="listSources",
    summary="List Sources",
    responses=COMMON_ERRORS,
    dependencies=READ_LIMIT,
)
@inject
async def list_sources(
    page: Pagination,
    is_enabled: Annotated[bool | None, Query(alias="isEnabled")] = None,
    name: Annotated[str | None, Query(alias="name")] = None,
    use_cases: SourceRegistryUseCases = Depends(Provide[USE_CASES]),
) -> SourceList:
    result = await use_cases.list(
        is_enabled=is_enabled,
        name_contains=name,
        offset=page.offset,
        limit=page.page_size,
    )
    return SourceList(
        sources=[SourceResponse.from_entity(s) for s in result.sources],
        page_info=PageInfo(page=page.page, page_size=page.page_size, total_count=result.total),
    )


@router.get(
    "/{source_id}",
    response_model=SourceResponse,
    operation_id="getSource",
    summary="Get Source",
    responses=SOURCE_ERRORS,
    dependencies=READ_LIMIT,
)
@inject
async def get_source(
    source_id: UUID,
    use_cases: SourceRegistryUseCases = Depends(Provide[USE_CASES]),
) -> SourceResponse:
    return SourceResponse.from_entity(await use_cases.get(source_id))


@router.patch(
    "/{source_id}",
    response_model=SourceResponse,
    operation_id="updateSource",
    summary="Update Source",
    responses={**SOURCE_ERRORS, 409: _problem("Source name already exists or no details changed")},
    dependencies=WRITE_LIMIT,
)
@inject
async def update_source(
    source_id: UUID,
    body: SourceUpdate,
    current_user: CurrentUserDep,
    use_cases: SourceRegistryUseCases = Depends(Provide[USE_CASES]),
) -> SourceResponse:
    command = UpdateSourceCommand(
        name=body.name,
        source_urls=body.source_urls,
        updated_by=current_user.user_id,
    )
    if "description" in body.model_fields_set:
        command = replace(command, description=body.description)
    source = await use_cases.update(source_id, command)
    return SourceResponse.from_entity(source)


@router.post(
    "/{source_id}:enable",
    response_model=SourceResponse,
    operation_id="enableSource",
    summary="Enable Source",
    responses={**SOURCE_ERRORS, 409: _problem("Source is already enabled or is not ready")},
    dependencies=WRITE_LIMIT,
)
@inject
async def enable_source(
    source_id: UUID,
    current_user: CurrentUserDep,
    use_cases: SourceRegistryUseCases = Depends(Provide[USE_CASES]),
) -> SourceResponse:
    return SourceResponse.from_entity(await use_cases.enable(source_id, actor_id=current_user.user_id))


@router.post(
    "/{source_id}:disable",
    response_model=SourceResponse,
    operation_id="disableSource",
    summary="Disable Source",
    responses={**SOURCE_ERRORS, 409: _problem("Source is already disabled")},
    dependencies=WRITE_LIMIT,
)
@inject
async def disable_source(
    source_id: UUID,
    current_user: CurrentUserDep,
    use_cases: SourceRegistryUseCases = Depends(Provide[USE_CASES]),
) -> SourceResponse:
    return SourceResponse.from_entity(await use_cases.disable(source_id, actor_id=current_user.user_id))


@router.delete(
    "/{source_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    operation_id="deleteSource",
    summary="Delete Source",
    responses={**SOURCE_ERRORS, 409: _problem("Source is enabled or still in use")},
    dependencies=WRITE_LIMIT,
)
@inject
async def delete_source(
    source_id: UUID,
    use_cases: SourceRegistryUseCases = Depends(Provide[USE_CASES]),
) -> Response:
    await use_cases.delete(source_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@registry_router.post(
    "/destinations",
    status_code=status.HTTP_201_CREATED,
    response_model=DestinationResponse,
    operation_id="registerDestination",
    summary="Register Destination",
    dependencies=WRITE_LIMIT,
)
@inject
async def register_destination(
    body: DestinationCreate,
    request: Request,
    response: Response,
    use_cases: SourceRegistryUseCases = Depends(Provide[USE_CASES]),
) -> DestinationResponse:
    destination = await use_cases.register_destination(
        RegisterDestinationCommand(
            name=body.name,
            gn_identifier=body.gn_identifier,
            latitude=body.latitude,
            longitude=body.longitude,
            category_ids=tuple(body.category_ids),
            description=body.description,
            youtube_urls=tuple(body.youtube_urls),
            image_urls=tuple(body.image_urls),
        )
    )
    response.headers["Location"] = f"{request.url.path.rstrip('/')}/{destination.id}"
    return DestinationResponse.from_entity(destination)


@registry_router.post(
    "/facilities",
    status_code=status.HTTP_201_CREATED,
    response_model=FacilityResponse,
    operation_id="registerFacility",
    summary="Register Facility",
    dependencies=WRITE_LIMIT,
)
@inject
async def register_facility(
    body: FacilityCreate,
    request: Request,
    response: Response,
    use_cases: SourceRegistryUseCases = Depends(Provide[USE_CASES]),
) -> FacilityResponse:
    facility = await use_cases.register_facility(
        RegisterFacilityCommand(
            name=body.name,
            latitude=body.latitude,
            longitude=body.longitude,
            category_ids=tuple(body.category_ids),
            details=body.details,
        )
    )
    response.headers["Location"] = f"{request.url.path.rstrip('/')}/{facility.id}"
    return FacilityResponse.from_entity(facility)


@registry_router.post(
    "/destinations/{destination_id}/facilities",
    status_code=status.HTTP_201_CREATED,
    response_model=DestinationFacilityResponse,
    operation_id="linkDestinationFacility",
    summary="Link Destination Facility",
    dependencies=WRITE_LIMIT,
)
@inject
async def link_destination_facility(
    destination_id: UUID,
    body: LinkFacilityRequest,
    use_cases: SourceRegistryUseCases = Depends(Provide[USE_CASES]),
) -> DestinationFacilityResponse:
    link = await use_cases.link_facility(
        LinkFacilityCommand(
            destination_id=destination_id,
            facility_id=body.facility_id,
            distance_meters=body.distance_meters,
            distance_type=body.distance_type,
        )
    )
    return DestinationFacilityResponse.from_entity(link)


@registry_router.post(
    "/source-references",
    status_code=status.HTTP_201_CREATED,
    response_model=SourceReferenceResponse,
    operation_id="addSourceReference",
    summary="Add Source Reference",
    dependencies=WRITE_LIMIT,
)
@inject
async def add_source_reference(
    body: SourceReferenceCreate,
    request: Request,
    response: Response,
    use_cases: SourceRegistryUseCases = Depends(Provide[USE_CASES]),
) -> SourceReferenceResponse:
    source = await use_cases.add_source_reference(
        AddSourceReferenceCommand(
            url=body.url,
            destination_id=body.destination_id,
            facility_id=body.facility_id,
        )
    )
    response.headers["Location"] = f"{request.url.path.rstrip('/')}/{source.id}"
    return SourceReferenceResponse.from_entity(source)


@registry_router.post(
    "/destinations/{destination_id}:approve",
    response_model=DestinationResponse,
    operation_id="approveDestination",
    summary="Approve Destination",
    dependencies=WRITE_LIMIT,
)
@inject
async def approve_destination(
    destination_id: UUID,
    use_cases: SourceRegistryUseCases = Depends(Provide[USE_CASES]),
) -> DestinationResponse:
    return DestinationResponse.from_entity(await use_cases.approve_destination(destination_id))


@registry_router.post(
    "/facilities/{facility_id}:approve",
    response_model=FacilityResponse,
    operation_id="approveFacility",
    summary="Approve Facility",
    dependencies=WRITE_LIMIT,
)
@inject
async def approve_facility(
    facility_id: UUID,
    use_cases: SourceRegistryUseCases = Depends(Provide[USE_CASES]),
) -> FacilityResponse:
    return FacilityResponse.from_entity(await use_cases.approve_facility(facility_id))


@registry_router.post(
    "/sources/registry:auto-approve",
    response_model=AutoApprovalResponse,
    operation_id="runAutoApprovalPipeline",
    summary="Run Two-Phase Automated Approval Pipeline",
    responses=COMMON_ERRORS,
    dependencies=WRITE_LIMIT,
)
@inject
async def run_auto_approval_pipeline(
    body: AutoApprovalRequest | None = None,
    use_cases: SourceRegistryUseCases = Depends(Provide[USE_CASES]),
) -> AutoApprovalResponse:
    limit = body.limit if body is not None else 100
    result = await use_cases.run_automated_approval_pipeline(limit=limit)
    return AutoApprovalResponse(
        destinations_approved=result.destinations_approved,
        facilities_approved=result.facilities_approved,
        skipped=result.skipped,
    )


@registry_router.post(
    "/destinations/{destination_id}:reindex",
    response_model=ReindexAcceptedResponse,
    status_code=status.HTTP_202_ACCEPTED,
    operation_id="reindexDestination",
    summary="Reindex Approved Destination",
    responses={**COMMON_ERRORS, 404: _problem("Destination not found")},
    dependencies=WRITE_LIMIT,
)
@inject
async def reindex_destination(
    destination_id: UUID,
    use_cases: SourceRegistryUseCases = Depends(Provide[USE_CASES]),
) -> ReindexAcceptedResponse:
    await use_cases.request_reindex_destination(destination_id)
    return ReindexAcceptedResponse(record_id=destination_id)


@registry_router.post(
    "/facilities/{facility_id}:reindex",
    response_model=ReindexAcceptedResponse,
    status_code=status.HTTP_202_ACCEPTED,
    operation_id="reindexFacility",
    summary="Reindex Approved Facility",
    responses={**COMMON_ERRORS, 404: _problem("Facility not found")},
    dependencies=WRITE_LIMIT,
)
@inject
async def reindex_facility(
    facility_id: UUID,
    use_cases: SourceRegistryUseCases = Depends(Provide[USE_CASES]),
) -> ReindexAcceptedResponse:
    await use_cases.request_reindex_facility(facility_id)
    return ReindexAcceptedResponse(record_id=facility_id)


@registry_router.get(
    "/destinations",
    response_model=DestinationList,
    operation_id="listDestinations",
    summary="List Destinations",
    responses=COMMON_ERRORS,
    dependencies=READ_LIMIT,
)
@inject
async def list_destinations(
    page: Pagination,
    status: Annotated[RecordStatus | None, Query()] = None,
    gn_identifier: Annotated[str | None, Query(alias="gnIdentifier")] = None,
    name: Annotated[str | None, Query()] = None,
    use_cases: SourceRegistryUseCases = Depends(Provide[USE_CASES]),
) -> DestinationList:
    result = await use_cases.list_destinations(
        status=status,
        gn_identifier=gn_identifier,
        name_contains=name,
        offset=page.offset,
        limit=page.page_size,
    )
    return DestinationList(
        destinations=[DestinationResponse.from_entity(d) for d in result.destinations],
        page_info=PageInfo(page=page.page, page_size=page.page_size, total_count=result.total),
    )


@registry_router.get(
    "/destinations/{destination_id}",
    response_model=DestinationResponse,
    operation_id="getDestination",
    summary="Get Destination",
    responses={**COMMON_ERRORS, 404: _problem("Destination not found")},
    dependencies=READ_LIMIT,
)
@inject
async def get_destination(
    destination_id: UUID,
    use_cases: SourceRegistryUseCases = Depends(Provide[USE_CASES]),
) -> DestinationResponse:
    return DestinationResponse.from_entity(await use_cases.get_destination(destination_id))


@registry_router.get(
    "/facilities",
    response_model=FacilityList,
    operation_id="listFacilities",
    summary="List Facilities",
    responses=COMMON_ERRORS,
    dependencies=READ_LIMIT,
)
@inject
async def list_facilities(
    page: Pagination,
    status: Annotated[RecordStatus | None, Query()] = None,
    name: Annotated[str | None, Query()] = None,
    use_cases: SourceRegistryUseCases = Depends(Provide[USE_CASES]),
) -> FacilityList:
    result = await use_cases.list_facilities(
        status=status,
        name_contains=name,
        offset=page.offset,
        limit=page.page_size,
    )
    return FacilityList(
        facilities=[FacilityResponse.from_entity(f) for f in result.facilities],
        page_info=PageInfo(page=page.page, page_size=page.page_size, total_count=result.total),
    )


@registry_router.get(
    "/facilities/{facility_id}",
    response_model=FacilityResponse,
    operation_id="getFacility",
    summary="Get Facility",
    responses={**COMMON_ERRORS, 404: _problem("Facility not found")},
    dependencies=READ_LIMIT,
)
@inject
async def get_facility(
    facility_id: UUID,
    use_cases: SourceRegistryUseCases = Depends(Provide[USE_CASES]),
) -> FacilityResponse:
    return FacilityResponse.from_entity(await use_cases.get_facility(facility_id))


@registry_router.post(
    "/categories",
    response_model=CategoryResponse,
    status_code=status.HTTP_201_CREATED,
    operation_id="createCategory",
    summary="Create Category",
    responses=COMMON_ERRORS,
    dependencies=WRITE_LIMIT,
)
@inject
async def create_category(
    body: CategoryCreate,
    response: Response,
    use_cases: SourceRegistryUseCases = Depends(Provide[USE_CASES]),
) -> CategoryResponse:
    category = await use_cases.create_category(
        CreateCategoryCommand(
            code=body.code,
            name=body.name,
            type=body.type,
            is_active=body.is_active,
            parent_category_id=body.parent_category_id,
        )
    )
    response.headers["Location"] = f"/v1/source-registry/categories/{category.id}"
    return CategoryResponse.from_record(category)


@registry_router.get(
    "/categories",
    response_model=CategoryList,
    operation_id="listCategories",
    summary="List Categories",
    responses=COMMON_ERRORS,
    dependencies=READ_LIMIT,
)
@inject
async def list_categories(
    type: Annotated[CategoryType | None, Query()] = None,
    active_only: Annotated[bool, Query(alias="activeOnly")] = True,
    parent_category_id: Annotated[UUID | None, Query(alias="parentCategoryId")] = None,
    roots_only: Annotated[bool, Query(alias="rootsOnly")] = False,
    use_cases: SourceRegistryUseCases = Depends(Provide[USE_CASES]),
) -> CategoryList:
    categories = await use_cases.list_categories(
        category_type=type,
        active_only=active_only,
        parent_category_id=parent_category_id,
        roots_only=roots_only,
    )
    if roots_only or parent_category_id is not None:
        return CategoryList(categories=[CategoryResponse.from_record(c) for c in categories])
    return CategoryList.from_tree(categories)


@registry_router.get(
    "/categories/{category_id}",
    response_model=CategoryResponse,
    operation_id="getCategory",
    summary="Get Category",
    responses={**COMMON_ERRORS, 404: _problem("Category not found")},
    dependencies=READ_LIMIT,
)
@inject
async def get_category(
    category_id: UUID,
    use_cases: SourceRegistryUseCases = Depends(Provide[USE_CASES]),
) -> CategoryResponse:
    return CategoryResponse.from_record(await use_cases.get_category(category_id))


@registry_router.get(
    "/categories/{category_id}/children",
    response_model=CategoryList,
    operation_id="listCategoryChildren",
    summary="List Category Children",
    responses={**COMMON_ERRORS, 404: _problem("Category not found")},
    dependencies=READ_LIMIT,
)
@inject
async def list_category_children(
    category_id: UUID,
    active_only: Annotated[bool, Query(alias="activeOnly")] = True,
    use_cases: SourceRegistryUseCases = Depends(Provide[USE_CASES]),
) -> CategoryList:
    children = await use_cases.list_category_children(category_id, active_only=active_only)
    return CategoryList(categories=[CategoryResponse.from_record(c) for c in children])


@registry_router.get(
    "/facility-category-snapshot",
    response_model=FacilityCategorySnapshotList,
    operation_id="listFacilityCategorySnapshot",
    summary="List Facility Category Snapshot",
    responses=COMMON_ERRORS,
    dependencies=READ_LIMIT,
)
@inject
async def list_facility_category_snapshot(
    use_cases: SourceRegistryUseCases = Depends(Provide[USE_CASES]),
) -> FacilityCategorySnapshotList:
    """Read-only snapshot: every destination paired with every facility-type category."""
    snapshots = await use_cases.list_facility_category_snapshot()
    items = [FacilityCategorySnapshotItem.from_record(record) for record in snapshots]
    return FacilityCategorySnapshotList(snapshots=items, total_count=len(items))


@registry_router.get(
    "/destinations/{destination_id}/facilities",
    response_model=DestinationFacilityList,
    operation_id="listDestinationFacilities",
    summary="List Destination Facilities",
    responses={**COMMON_ERRORS, 404: _problem("Destination not found")},
    dependencies=READ_LIMIT,
)
@inject
async def list_destination_facilities(
    destination_id: UUID,
    use_cases: SourceRegistryUseCases = Depends(Provide[USE_CASES]),
) -> DestinationFacilityList:
    linked = await use_cases.list_destination_facilities(destination_id)
    return DestinationFacilityList(facilities=[LinkedFacilityResponse.from_record(item) for item in linked])


@registry_router.get(
    "/source-references",
    response_model=SourceReferenceList,
    operation_id="listSourceReferences",
    summary="List Source References",
    responses=COMMON_ERRORS,
    dependencies=READ_LIMIT,
)
@inject
async def list_source_references(
    destination_id: Annotated[UUID | None, Query(alias="destinationId")] = None,
    facility_id: Annotated[UUID | None, Query(alias="facilityId")] = None,
    use_cases: SourceRegistryUseCases = Depends(Provide[USE_CASES]),
) -> SourceReferenceList:
    refs = await use_cases.list_source_references(destination_id=destination_id, facility_id=facility_id)
    return SourceReferenceList(source_references=[SourceReferenceResponse.from_entity(r) for r in refs])
