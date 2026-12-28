"""HTTP router for the user_profile module."""

from uuid import UUID

from dependency_injector.wiring import Provide, inject
from fastapi import APIRouter, Depends, Request, Response, status
from platform_kit.access import require_access

from app.core.security import rate_limit
from app.modules.auth.dependencies import CurrentUserDep
from app.modules.user_profile.application.use_cases import (
    CreateUserPreferencesCommand,
    CreateUserProfileCommand,
    UpdateUserPreferencesCommand,
    UpdateUserProfileCommand,
    UserProfileUseCases,
)
from app.modules.user_profile.schemas import (
    PersonalizationResponse,
    PreferencesCreate,
    PreferencesResponse,
    PreferencesUpdate,
    PreferredFeatureCreate,
    PreferredFeatureReplace,
    PreferredFeatureResponse,
    ProfileCreate,
    ProfileResponse,
    ProfileUpdate,
)

router = APIRouter(prefix="/profiles", tags=["user-profile"], dependencies=[require_access()])
internal_router = APIRouter(
    prefix="/internal/v1/profiles",
    tags=["internal-user-profile"],
    dependencies=[require_access()],
)

READ_LIMIT = [rate_limit("200/minute")]
WRITE_LIMIT = [rate_limit("60/minute")]
USE_CASES = "user_profile.use_cases"


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    response_model=ProfileResponse,
    operation_id="createUserProfile",
    summary="Create my user profile",
    dependencies=WRITE_LIMIT,
)
@inject
async def create_user_profile(
    body: ProfileCreate,
    current_user: CurrentUserDep,
    request: Request,
    response: Response,
    use_cases: UserProfileUseCases = Depends(Provide[USE_CASES]),
) -> ProfileResponse:
    profile = await use_cases.create_profile(
        CreateUserProfileCommand(
            identity_user_id=current_user.user_id,
            first_name=body.first_name,
            last_name=body.last_name,
        )
    )
    response.headers["Location"] = f"{request.url.path.rstrip('/')}/me"
    return ProfileResponse.from_entity(profile)


@router.get(
    "/me",
    response_model=ProfileResponse,
    operation_id="getMyProfile",
    summary="Get my user profile",
    dependencies=READ_LIMIT,
)
@inject
async def get_my_profile(
    current_user: CurrentUserDep,
    use_cases: UserProfileUseCases = Depends(Provide[USE_CASES]),
) -> ProfileResponse:
    return ProfileResponse.from_entity(await use_cases.get_profile(current_user.user_id))


@router.patch(
    "/me",
    response_model=ProfileResponse,
    operation_id="updateMyProfile",
    summary="Update my user profile",
    dependencies=WRITE_LIMIT,
)
@inject
async def update_my_profile(
    body: ProfileUpdate,
    current_user: CurrentUserDep,
    use_cases: UserProfileUseCases = Depends(Provide[USE_CASES]),
) -> ProfileResponse:
    kwargs: dict[str, str | None] = {}
    if "first_name" in body.model_fields_set:
        kwargs["first_name"] = body.first_name
    if "last_name" in body.model_fields_set:
        kwargs["last_name"] = body.last_name
    profile = await use_cases.update_profile(current_user.user_id, UpdateUserProfileCommand(**kwargs))
    return ProfileResponse.from_entity(profile)


@router.delete(
    "/me",
    status_code=status.HTTP_204_NO_CONTENT,
    operation_id="deleteMyProfile",
    summary="Delete my user profile",
    dependencies=WRITE_LIMIT,
)
@inject
async def delete_my_profile(
    current_user: CurrentUserDep,
    use_cases: UserProfileUseCases = Depends(Provide[USE_CASES]),
) -> Response:
    await use_cases.delete_profile(current_user.user_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get(
    "/me/preferences",
    response_model=PreferencesResponse,
    operation_id="getMyPreferences",
    summary="Get my travel preferences",
    dependencies=READ_LIMIT,
)
@inject
async def get_my_preferences(
    current_user: CurrentUserDep,
    use_cases: UserProfileUseCases = Depends(Provide[USE_CASES]),
) -> PreferencesResponse:
    bundle = await use_cases.get_preferences(current_user.user_id)
    return PreferencesResponse.from_bundle(bundle)


@router.post(
    "/me/preferences",
    status_code=status.HTTP_201_CREATED,
    response_model=PreferencesResponse,
    operation_id="createMyPreferences",
    summary="Create my travel preferences",
    dependencies=WRITE_LIMIT,
)
@inject
async def create_my_preferences(
    body: PreferencesCreate,
    current_user: CurrentUserDep,
    use_cases: UserProfileUseCases = Depends(Provide[USE_CASES]),
) -> PreferencesResponse:
    bundle = await use_cases.create_preferences(
        current_user.user_id,
        CreateUserPreferencesCommand(
            preferred_transportation=body.preferred_transportation,
            preferred_accommodation=body.preferred_accommodation,
        ),
    )
    return PreferencesResponse.from_bundle(bundle)


@router.patch(
    "/me/preferences",
    response_model=PreferencesResponse,
    operation_id="updateMyPreferences",
    summary="Update my travel preferences",
    dependencies=WRITE_LIMIT,
)
@inject
async def update_my_preferences(
    body: PreferencesUpdate,
    current_user: CurrentUserDep,
    use_cases: UserProfileUseCases = Depends(Provide[USE_CASES]),
) -> PreferencesResponse:
    kwargs: dict[str, object] = {}
    for field_name in ("preferred_transportation", "preferred_accommodation"):
        if field_name in body.model_fields_set:
            kwargs[field_name] = getattr(body, field_name)
    bundle = await use_cases.update_preferences(
        current_user.user_id,
        UpdateUserPreferencesCommand(**kwargs),  # type: ignore[arg-type]
    )
    return PreferencesResponse.from_bundle(bundle)


@router.post(
    "/me/preferences/features",
    status_code=status.HTTP_201_CREATED,
    response_model=PreferredFeatureResponse,
    operation_id="addMyPreferredFeature",
    summary="Add a preferred feature subcategory",
    dependencies=WRITE_LIMIT,
)
@inject
async def add_my_preferred_feature(
    body: PreferredFeatureCreate,
    current_user: CurrentUserDep,
    use_cases: UserProfileUseCases = Depends(Provide[USE_CASES]),
) -> PreferredFeatureResponse:
    feature = await use_cases.add_preferred_feature(current_user.user_id, body.subcategory_ref)
    return PreferredFeatureResponse.from_entity(feature)


@router.put(
    "/me/preferences/features",
    response_model=list[PreferredFeatureResponse],
    operation_id="replaceMyPreferredFeatures",
    summary="Replace my preferred feature subcategories",
    dependencies=WRITE_LIMIT,
)
@inject
async def replace_my_preferred_features(
    body: PreferredFeatureReplace,
    current_user: CurrentUserDep,
    use_cases: UserProfileUseCases = Depends(Provide[USE_CASES]),
) -> list[PreferredFeatureResponse]:
    features = await use_cases.replace_preferred_features(current_user.user_id, body.subcategory_refs)
    return [PreferredFeatureResponse.from_entity(f) for f in features]


@router.delete(
    "/me/preferences/features/{feature_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    operation_id="removeMyPreferredFeature",
    summary="Remove a preferred feature subcategory",
    dependencies=WRITE_LIMIT,
)
@inject
async def remove_my_preferred_feature(
    feature_id: UUID,
    current_user: CurrentUserDep,
    use_cases: UserProfileUseCases = Depends(Provide[USE_CASES]),
) -> Response:
    await use_cases.remove_preferred_feature(current_user.user_id, feature_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@internal_router.get(
    "/{identity_user_id}/personalization",
    response_model=PersonalizationResponse,
    operation_id="getUserPersonalization",
    summary="Get user personalization for internal services",
    dependencies=READ_LIMIT,
)
@inject
async def get_user_personalization(
    identity_user_id: UUID,
    use_cases: UserProfileUseCases = Depends(Provide[USE_CASES]),
) -> PersonalizationResponse:
    model = await use_cases.get_personalization(identity_user_id)
    return PersonalizationResponse.from_model(model)
