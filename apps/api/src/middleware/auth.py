"""FastAPI authentication, CSRF/origin validation, RBAC, and tenant isolation dependencies."""

from collections.abc import Callable, Generator
from dataclasses import dataclass
import hmac
from typing import Optional
from urllib.parse import urlparse

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from backend.modules.audit.adapters.audit_repository import SqlAlchemyAuditRepository
from backend.modules.identity_access.adapters.models import UserModel
from backend.modules.identity_access.adapters.repositories import (
    SqlAlchemyRefreshTokenRepository,
    SqlAlchemyUserRepository,
)
from backend.modules.identity_access.domain.tokens import (
    AccessTokenClaims,
    JwtAccessTokenService,
)
from backend.modules.organization.adapters.repositories import (
    SqlAlchemyOrganizationRepository,
)
from backend.platform.authorization import Permission, permissions_for_role
from backend.platform.context import RequestContext, TenantContext
from backend.platform.errors.exceptions import (
    AuthenticationError,
    DatabaseUnavailableError,
    OrganizationContextRequiredError,
    PermissionDeniedError,
)
from backend.platform.observability.logging import correlation_id_ctx
from backend.platform.persistence.database import utc_now
from src.config.settings import Settings

ACCESS_COOKIE_NAME = "matrix_access_token"
REFRESH_COOKIE_NAME = "matrix_refresh_token"
CSRF_COOKIE_NAME = "matrix_csrf_token"
CSRF_HEADER_NAME = "X-CSRF-Token"
ORG_HEADER_NAME = "X-Organization-ID"
_STATE_CHANGING_METHODS = {"POST", "PUT", "PATCH", "DELETE"}


@dataclass(frozen=True, slots=True)
class AuthenticatedPrincipal:
    user: UserModel
    claims: AccessTokenClaims
    auth_via_cookie: bool


def get_settings(request: Request) -> Settings:
    return request.app.state.settings


def get_token_service(request: Request) -> JwtAccessTokenService:
    return request.app.state.token_service


def get_correlation_id(request: Request) -> str:
    return getattr(request.state, "correlation_id", correlation_id_ctx.get())


def get_db_session(request: Request) -> Generator[Session, None, None]:
    manager = getattr(request.app.state, "db_session_manager", None)
    if manager is None:
        raise DatabaseUnavailableError(
            message="Database connection manager is not configured."
        )
    yield from manager.get_session()


def _extract_origin_from_headers(request: Request) -> Optional[str]:
    origin = request.headers.get("Origin")
    if origin:
        return origin.rstrip("/")
    referer = request.headers.get("Referer")
    if referer:
        parsed = urlparse(referer)
        if parsed.scheme and parsed.netloc:
            return f"{parsed.scheme}://{parsed.netloc}"
    return None


def validate_browser_origin(request: Request, settings: Settings) -> None:
    """Validate browser Origin/Referer against CORS_ALLOWED_ORIGINS when present."""
    if request.method.upper() not in _STATE_CHANGING_METHODS:
        return
    origin = _extract_origin_from_headers(request)
    if origin is not None and origin not in settings.CORS_ALLOWED_ORIGINS:
        raise PermissionDeniedError(
            "Request origin is not permitted.",
            code="CSRF_ORIGIN_DENIED",
        )


def validate_cookie_csrf(
    request: Request,
    settings: Settings,
    *,
    using_cookie: bool,
) -> None:
    """Enforce Origin + double-submit CSRF token for cookie-authenticated mutations."""
    validate_browser_origin(request, settings)
    if not using_cookie or request.method.upper() not in _STATE_CHANGING_METHODS:
        return

    cookie_csrf = request.cookies.get(CSRF_COOKIE_NAME, "")
    header_csrf = request.headers.get(CSRF_HEADER_NAME, "")
    if not cookie_csrf or not header_csrf or not hmac.compare_digest(cookie_csrf, header_csrf):
        raise PermissionDeniedError(
            "CSRF token missing or invalid.",
            code="CSRF_VALIDATION_FAILED",
        )


def _extract_bearer_token(request: Request) -> Optional[str]:
    auth_header = request.headers.get("Authorization", "")
    if not auth_header:
        return None
    parts = auth_header.split(" ", 1)
    if len(parts) != 2 or parts[0].lower() != "bearer" or not parts[1].strip():
        raise AuthenticationError(
            "Malformed Authorization header.",
            code="INVALID_TOKEN",
        )
    return parts[1].strip()


def get_authenticated_principal(
    request: Request,
    settings: Settings = Depends(get_settings),
    token_service: JwtAccessTokenService = Depends(get_token_service),
    session: Session = Depends(get_db_session),
) -> AuthenticatedPrincipal:
    """Authenticate caller via Bearer header or HttpOnly cookie and verify active user."""
    bearer = _extract_bearer_token(request)
    if bearer is not None:
        raw_token = bearer
        auth_via_cookie = False
    else:
        raw_token = request.cookies.get(ACCESS_COOKIE_NAME, "").strip()
        auth_via_cookie = True

    if not raw_token:
        raise AuthenticationError("Authentication credentials are required.")

    validate_cookie_csrf(request, settings, using_cookie=auth_via_cookie)
    claims = token_service.decode_token(raw_token)

    user = SqlAlchemyUserRepository(session).get_by_id(claims.user_id)
    if user is None or not user.is_active:
        raise AuthenticationError(
            "User account is inactive or unavailable.",
            code="ACCOUNT_INACTIVE",
        )

    session_active = SqlAlchemyRefreshTokenRepository(session).has_active_family(
        user_id=user.id,
        family_id=claims.session_id,
        now=utc_now(),
    )
    if not session_active:
        raise AuthenticationError(
            "Session has been revoked or expired.",
            code="TOKEN_REVOKED",
        )

    request.state.request_context = RequestContext(
        correlation_id=get_correlation_id(request),
        actor_id=user.id,
        is_platform_super_admin=user.is_platform_super_admin,
    )
    return AuthenticatedPrincipal(
        user=user,
        claims=claims,
        auth_via_cookie=auth_via_cookie,
    )


def get_active_tenant_context(
    request: Request,
    principal: AuthenticatedPrincipal = Depends(get_authenticated_principal),
    session: Session = Depends(get_db_session),
) -> TenantContext:
    """Resolve and verify active organization membership; never trust client IDs blindly."""
    path_org_id = request.path_params.get("organization_id")
    header_org_id = request.headers.get(ORG_HEADER_NAME, "").strip() or None

    if path_org_id and header_org_id and path_org_id != header_org_id:
        raise PermissionDeniedError(
            "Organization header does not match target resource tenant.",
            code="TENANT_CONTEXT_MISMATCH",
        )

    resolved_org_id = path_org_id or header_org_id or principal.claims.active_organization_id
    if not resolved_org_id:
        raise OrganizationContextRequiredError(
            "An active organization context is required."
        )

    org_repo = SqlAlchemyOrganizationRepository(session)
    match = org_repo.get_active_membership_for_user(
        organization_id=resolved_org_id,
        user_id=principal.user.id,
    )
    if match is None:
        SqlAlchemyAuditRepository(session).record(
            event_type="tenant.access.denied",
            outcome="denied",
            actor_user_id=principal.user.id,
            target_type="organization",
            target_id=resolved_org_id,
            correlation_id=get_correlation_id(request),
        )
        session.commit()
        raise PermissionDeniedError(
            "You do not have active membership in the requested organization.",
            code="ORGANIZATION_ACCESS_DENIED",
        )

    org, membership = match
    tenant_ctx = TenantContext(
        organization_id=org.id,
        membership_id=membership.id,
        role_code=membership.role_code,
        permissions=permissions_for_role(membership.role_code),
    )
    request.state.request_context = RequestContext(
        correlation_id=get_correlation_id(request),
        tenant=tenant_ctx,
        actor_id=principal.user.id,
        is_platform_super_admin=principal.user.is_platform_super_admin,
    )
    return tenant_ctx


def require_permission(permission: Permission) -> Callable[..., TenantContext]:
    """FastAPI dependency factory enforcing tenant-level RBAC permission."""

    def _dependency(
        request: Request,
        principal: AuthenticatedPrincipal = Depends(get_authenticated_principal),
        tenant_ctx: TenantContext = Depends(get_active_tenant_context),
        session: Session = Depends(get_db_session),
    ) -> TenantContext:
        if not tenant_ctx.has_permission(permission.value):
            SqlAlchemyAuditRepository(session).record(
                event_type="rbac.permission.denied",
                outcome="denied",
                organization_id=tenant_ctx.organization_id,
                actor_user_id=principal.user.id,
                correlation_id=get_correlation_id(request),
                metadata={"required_permission": permission.value},
            )
            session.commit()
            raise PermissionDeniedError(
                f"Missing required permission '{permission.value}'."
            )
        return tenant_ctx

    return _dependency


def require_platform_super_admin(
    request: Request,
    principal: AuthenticatedPrincipal = Depends(get_authenticated_principal),
    session: Session = Depends(get_db_session),
) -> AuthenticatedPrincipal:
    """Strictly isolate Platform Super Admin endpoints from tenant roles."""
    if not principal.user.is_platform_super_admin:
        SqlAlchemyAuditRepository(session).record(
            event_type="platform.access.denied",
            outcome="denied",
            actor_user_id=principal.user.id,
            correlation_id=get_correlation_id(request),
        )
        session.commit()
        raise PermissionDeniedError(
            "Platform Super Admin privileges are required.",
            code="PLATFORM_ADMIN_REQUIRED",
        )
    return principal
