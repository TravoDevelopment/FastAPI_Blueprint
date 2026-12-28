"""Router registry: every module router is mounted here under its API version."""

from fastapi import APIRouter

from app.modules.favorite_places.router import router as favorite_places_router
from app.modules.user_profile.router import internal_router as internal_user_profile_router
from app.modules.user_profile.router import router as user_profile_router

api_v1 = APIRouter(prefix="/v1")
api_v1.include_router(user_profile_router)
api_v1.include_router(favorite_places_router)

API_ROUTERS = [api_v1, internal_user_profile_router]
