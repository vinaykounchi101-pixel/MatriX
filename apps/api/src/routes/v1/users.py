"""Thin HTTP routes for authenticated user profile and session context."""

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from backend.modules.identity_access.application.auth_service import AuthService
from backend.modules.identity_access.domain.tokens import JwtAccessTokenService
from src.config.settings import Settings
from src.middleware.auth import (
    AuthenticatedPrincipal,
    ORG_HEADER_NAME,
    get_authenticated_principal,
    get_db_session,
    get_settings,
    get_token_service,
)
from src.response_mapping.auth_schemas import (
    CurrentUserResponse,
    MembershipSummaryResponse,
    UserResponse,
)

router = APIRouter(prefix="/users", tags=["Users"])


@router.get(
    "/me",
    response_model=CurrentUserResponse,
    summary="Return authenticated user profile, active organization context, and memberships",
)
def get_me(
    request: Request,
    principal: AuthenticatedPrincipal = Depends(get_authenticated_principal),
    settings: Settings = Depends(get_settings),
    token_service: JwtAccessTokenService = Depends(get_token_service),
    session: Session = Depends(get_db_session),
) -> CurrentUserResponse:
    requested_org_id = (
        request.headers.get(ORG_HEADER_NAME, "").strip()
        or principal.claims.active_organization_id
    )
    service = AuthService(
        session,
        token_service=token_service,
        refresh_expire_days=settings.REFRESH_TOKEN_EXPIRE_DAYS,
        max_login_attempts=settings.AUTH_MAX_LOGIN_ATTEMPTS,
        lockout_minutes=settings.AUTH_LOCKOUT_MINUTES,
    )
    profile = service.get_current_user_profile(
        user=principal.user,
        requested_organization_id=requested_org_id,
    )
    return CurrentUserResponse(
        user=UserResponse(
            id=profile.user.id,
            email=profile.user.email,
            full_name=profile.user.full_name,
            is_active=profile.user.is_active,
            is_platform_super_admin=profile.user.is_platform_super_admin,
            created_at=profile.user.created_at,
        ),
        active_organization_id=profile.active_organization_id,
        active_role_code=profile.active_role_code,
        active_permissions=sorted(profile.active_permissions),
        memberships=[
            MembershipSummaryResponse(
                membership_id=item.membership.id,
                organization_id=item.organization.id,
                organization_name=item.organization.name,
                organization_slug=item.organization.slug,
                industry_key=item.organization.industry_key,
                organization_status=item.organization.status,
                role_code=item.membership.role_code,
                membership_status=item.membership.status,
                permissions=sorted(item.permissions),
            )
            for item in profile.memberships
        ],
    )
