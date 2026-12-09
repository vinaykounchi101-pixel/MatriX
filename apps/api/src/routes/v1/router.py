"""Version 1 API router."""

from fastapi import APIRouter

from src.routes.v1.accounts import router as accounts_router
from src.routes.v1.auth import router as auth_router
from src.routes.v1.contacts import router as contacts_router
from src.routes.v1.custom_fields import router as custom_fields_router
from src.routes.v1.health import router as health_router
from src.routes.v1.leads import router as leads_router
from src.routes.v1.opportunities import router as opportunities_router
from src.routes.v1.organizations import router as organizations_router
from src.routes.v1.pipelines import router as pipelines_router
from src.routes.v1.platform_admin import router as platform_admin_router
from src.routes.v1.teams import router as teams_router
from src.routes.v1.users import router as users_router

api_v1_router = APIRouter()
api_v1_router.include_router(health_router)
api_v1_router.include_router(auth_router)
api_v1_router.include_router(users_router)
api_v1_router.include_router(organizations_router)
api_v1_router.include_router(teams_router)
api_v1_router.include_router(custom_fields_router)
api_v1_router.include_router(accounts_router)
api_v1_router.include_router(contacts_router)
api_v1_router.include_router(leads_router)
api_v1_router.include_router(pipelines_router)
api_v1_router.include_router(opportunities_router)
api_v1_router.include_router(platform_admin_router)

