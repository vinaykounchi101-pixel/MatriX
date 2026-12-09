"""Restricted Platform Super Admin routes strictly isolated from tenant roles."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.modules.platform_operations.application.platform_admin_service import (
    PlatformAdminService,
)
from src.middleware.auth import (
    AuthenticatedPrincipal,
    get_db_session,
    require_platform_super_admin,
)
from src.response_mapping.organization_schemas import PlatformOverviewResponse

router = APIRouter(prefix="/platform", tags=["Platform Operations"])


@router.get(
    "/overview",
    response_model=PlatformOverviewResponse,
    summary="Restricted non-content platform overview for MatriX Super Admins only",
)
def get_platform_overview(
    _super_admin: AuthenticatedPrincipal = Depends(require_platform_super_admin),
    session: Session = Depends(get_db_session),
) -> PlatformOverviewResponse:
    overview = PlatformAdminService(session).get_overview()
    return PlatformOverviewResponse(
        total_users=overview.total_users,
        total_organizations=overview.total_organizations,
    )
