"""HTTP router for the favorite_places module."""

from uuid import UUID

from dependency_injector.wiring import Provide, inject
from fastapi import APIRouter, Depends, Request, Response, status
from platform_kit.access import require_access
from platform_kit.http.pagination import PageInfo, Pagination

from app.core.security import rate_limit
from app.modules.auth.dependencies import CurrentUserDep
from app.modules.favorite_places.application.use_cases import FavoritePlaceUseCases, SaveFavoritePlaceCommand
from app.modules.favorite_places.schemas import FavoritePlaceCreate, FavoritePlaceList, FavoritePlaceResponse

router = APIRouter(prefix="/profiles/me/favorites", tags=["favorite-places"], dependencies=[require_access()])

READ_LIMIT = [rate_limit("200/minute")]
WRITE_LIMIT = [rate_limit("60/minute")]
USE_CASES = "favorite_places.use_cases"


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    response_model=FavoritePlaceResponse,
    operation_id="saveMyFavoritePlace",
    summary="Save a favorite destination or facility",
    dependencies=WRITE_LIMIT,
)
@inject
async def save_my_favorite_place(
    body: FavoritePlaceCreate,
    current_user: CurrentUserDep,
    request: Request,
    response: Response,
    use_cases: FavoritePlaceUseCases = Depends(Provide[USE_CASES]),
) -> FavoritePlaceResponse:
    favorite = await use_cases.save_favorite(
        current_user.user_id,
        SaveFavoritePlaceCommand(place_type=body.place_type, place_ref=body.place_ref),
    )
    response.headers["Location"] = f"{request.url.path.rstrip('/')}/{favorite.id}"
    return FavoritePlaceResponse.from_entity(favorite)


@router.get(
    "",
    response_model=FavoritePlaceList,
    operation_id="listMyFavoritePlaces",
    summary="List my favorite places",
    dependencies=READ_LIMIT,
)
@inject
async def list_my_favorite_places(
    page: Pagination,
    current_user: CurrentUserDep,
    use_cases: FavoritePlaceUseCases = Depends(Provide[USE_CASES]),
) -> FavoritePlaceList:
    result = await use_cases.list_favorites(current_user.user_id, offset=page.offset, limit=page.page_size)
    return FavoritePlaceList(
        items=[FavoritePlaceResponse.from_entity(item) for item in result.items],
        page_info=PageInfo(page=page.page, page_size=page.page_size, total_count=result.total),
    )


@router.get(
    "/{favorite_id}",
    response_model=FavoritePlaceResponse,
    operation_id="getMyFavoritePlace",
    summary="Get one of my favorite places",
    dependencies=READ_LIMIT,
)
@inject
async def get_my_favorite_place(
    favorite_id: UUID,
    current_user: CurrentUserDep,
    use_cases: FavoritePlaceUseCases = Depends(Provide[USE_CASES]),
) -> FavoritePlaceResponse:
    return FavoritePlaceResponse.from_entity(await use_cases.get_favorite(current_user.user_id, favorite_id))


@router.delete(
    "/{favorite_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    operation_id="removeMyFavoritePlace",
    summary="Remove a favorite place",
    dependencies=WRITE_LIMIT,
)
@inject
async def remove_my_favorite_place(
    favorite_id: UUID,
    current_user: CurrentUserDep,
    use_cases: FavoritePlaceUseCases = Depends(Provide[USE_CASES]),
) -> Response:
    await use_cases.remove_favorite(current_user.user_id, favorite_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
