"""Version 1 API router."""

from fastapi import APIRouter

from src.routes.v1.auth import router as auth_router
from src.routes.v1.health import router as health_router
from src.routes.v1.organizations import router as organizations_router
from src.routes.v1.platform_admin import router as platform_admin_router
from src.routes.v1.users import router as users_router

api_v1_router = APIRouter()
api_v1_router.include_router(health_router)
api_v1_router.include_router(auth_router)
api_v1_router.include_router(users_router)
api_v1_router.include_router(organizations_router)
api_v1_router.include_router(platform_admin_router)

