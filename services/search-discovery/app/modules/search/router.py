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

from typing import Annotated
from uuid import UUID

from dependency_injector.wiring import Provide, inject
from fastapi import APIRouter, Depends, Query, Request, Response, status
from platform_kit.access import require_access
from platform_kit.http.pagination import PageInfo, Pagination

from app.core.security import rate_limit
from app.modules.search.application.use_cases import CreateSearchCommand, UpdateSearchCommand, SearchUseCases
from app.modules.search.domain.value_objects import SearchStatus
from app.modules.search.schemas import SearchCreate, SearchList, SearchResponse, SearchUpdate

# Mounted under /v1 in app/api.py, so these routes are /v1/search/...
router = APIRouter(prefix="/search", tags=["search"], dependencies=[require_access()])

READ_LIMIT = [rate_limit("200/minute")]
WRITE_LIMIT = [rate_limit("60/minute")]
USE_CASES = "search.use_cases"  # built by container.py


@router.post(
    "/",
    status_code=status.HTTP_201_CREATED,
    response_model=SearchResponse,
    operation_id="createSearch",
    summary="Create Search",
    dependencies=WRITE_LIMIT,
)
@inject
async def create_search(
    body: SearchCreate,
    request: Request,
    response: Response,
    use_cases: SearchUseCases = Depends(Provide[USE_CASES]),
) -> SearchResponse:
    search = await use_cases.create(CreateSearchCommand(name=body.name, code=body.code))
    response.headers["Location"] = f"{request.url.path.rstrip('/')}/{ search.id }"
    return SearchResponse.from_entity(search)


@router.get(
    "/",
    response_model=SearchList,
    operation_id="listSearch",
    summary="List Search",
    dependencies=READ_LIMIT,
)
@inject
async def list_search(
    page: Pagination,  # ?page=1&pageSize=20
    status_filter: Annotated[SearchStatus | None, Query(alias="status")] = None,  # ?status=active
    use_cases: SearchUseCases = Depends(Provide[USE_CASES]),
) -> SearchList:
    result = await use_cases.list(status=status_filter, offset=page.offset, limit=page.page_size)
    return SearchList(
        items=[SearchResponse.from_entity(x) for x in result.items],
        page_info=PageInfo(page=page.page, page_size=page.page_size, total_count=result.total),
    )


@router.get(
    "/{search_id}",
    response_model=SearchResponse,
    operation_id="getSearch",
    summary="Get Search",
    dependencies=READ_LIMIT,
)
@inject
async def get_search(
    search_id: UUID,
    use_cases: SearchUseCases = Depends(Provide[USE_CASES]),
) -> SearchResponse:
    return SearchResponse.from_entity(await use_cases.get(search_id))


@router.patch(
    "/{search_id}",
    response_model=SearchResponse,
    operation_id="updateSearch",
    summary="Update Search",
    dependencies=WRITE_LIMIT,
)
@inject
async def update_search(
    search_id: UUID,
    body: SearchUpdate,
    use_cases: SearchUseCases = Depends(Provide[USE_CASES]),
) -> SearchResponse:
    search = await use_cases.update(search_id, UpdateSearchCommand(name=body.name, code=body.code))
    return SearchResponse.from_entity(search)


@router.post(
    "/{search_id}:archive",
    response_model=SearchResponse,
    operation_id="archiveSearch",
    summary="Archive Search",
    dependencies=WRITE_LIMIT,
)
@inject
async def archive_search(
    search_id: UUID,
    use_cases: SearchUseCases = Depends(Provide[USE_CASES]),
) -> SearchResponse:
    return SearchResponse.from_entity(await use_cases.archive(search_id))


@router.post(
    "/{search_id}:restore",
    response_model=SearchResponse,
    operation_id="restoreSearch",
    summary="Restore Search",
    dependencies=WRITE_LIMIT,
)
@inject
async def restore_search(
    search_id: UUID,
    use_cases: SearchUseCases = Depends(Provide[USE_CASES]),
) -> SearchResponse:
    return SearchResponse.from_entity(await use_cases.restore(search_id))


@router.delete(
    "/{search_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    operation_id="deleteSearch",
    summary="Delete Search",
    dependencies=WRITE_LIMIT,
)
@inject
async def delete_search(
    search_id: UUID,
    use_cases: SearchUseCases = Depends(Provide[USE_CASES]),
) -> Response:
    await use_cases.delete(search_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
