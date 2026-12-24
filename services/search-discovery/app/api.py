"""Router registry: every module router is mounted here under its API version."""

from fastapi import APIRouter
from app.modules.search.router import router as search_router

api_v1 = APIRouter(prefix="/v1")
api_v1.include_router(search_router)

API_ROUTERS = [api_v1]
