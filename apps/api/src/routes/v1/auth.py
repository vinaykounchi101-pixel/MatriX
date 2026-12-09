"""Thin HTTP routes for custom FastAPI authentication."""

from typing import Optional

from fastapi import APIRouter, Body, Depends, Request, Response, status
from sqlalchemy.orm import Session

from backend.modules.identity_access.application.auth_service import (
    AuthService,
    AuthTokensResult,
)
from backend.modules.identity_access.domain.tokens import JwtAccessTokenService
from src.config.settings import Settings
from src.middleware.auth import (
    ACCESS_COOKIE_NAME,
    CSRF_COOKIE_NAME,
    REFRESH_COOKIE_NAME,
    _extract_bearer_token,
    get_correlation_id,
    get_db_session,
    get_settings,
    get_token_service,
    validate_browser_origin,
    validate_cookie_csrf,
)
from src.request_validation.auth_schemas import (
    LoginRequest,
    RefreshRequest,
    RegisterRequest,
)
from src.response_mapping.auth_schemas import (
    AuthSessionResponse,
    LogoutResponse,
    UserResponse,
)

router = APIRouter(prefix="/auth", tags=["Authentication"])


def _build_auth_service(
    session: Session, settings: Settings, token_service: JwtAccessTokenService
) -> AuthService:
    return AuthService(
        session,
        token_service=token_service,
        refresh_expire_days=settings.REFRESH_TOKEN_EXPIRE_DAYS,
        max_login_attempts=settings.AUTH_MAX_LOGIN_ATTEMPTS,
        lockout_minutes=settings.AUTH_LOCKOUT_MINUTES,
    )


def _is_secure_cookie(settings: Settings) -> bool:
    return settings.AUTH_COOKIE_SECURE or settings.APP_ENV in {"staging", "production"}


def _is_bearer_transport(request: Request) -> bool:
    """Only return raw tokens in JSON for explicit non-browser API/mobile clients."""
    has_browser_origin = bool(
        request.headers.get("Origin") or request.headers.get("Referer")
    )
    if has_browser_origin:
        return False
    return request.headers.get("X-Auth-Transport", "").strip().lower() == "bearer"


def set_auth_cookies(
    response: Response, settings: Settings, tokens: AuthTokensResult
) -> None:
    secure = _is_secure_cookie(settings)
    response.set_cookie(
        key=ACCESS_COOKIE_NAME,
        value=tokens.access_token,
        httponly=True,
        secure=secure,
        samesite=settings.AUTH_COOKIE_SAMESITE,
        path="/",
        max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
    )
    response.set_cookie(
        key=REFRESH_COOKIE_NAME,
        value=tokens.refresh_token,
        httponly=True,
        secure=secure,
        samesite=settings.AUTH_COOKIE_SAMESITE,
        path=f"{settings.API_V1_PREFIX}/auth",
        max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400,
    )
    response.set_cookie(
        key=CSRF_COOKIE_NAME,
        value=tokens.csrf_token,
        httponly=False,
        secure=secure,
        samesite=settings.AUTH_COOKIE_SAMESITE,
        path="/",
        max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400,
    )


def clear_auth_cookies(response: Response, settings: Settings) -> None:
    response.delete_cookie(key=ACCESS_COOKIE_NAME, path="/")
    response.delete_cookie(
        key=REFRESH_COOKIE_NAME, path=f"{settings.API_V1_PREFIX}/auth"
    )
    response.delete_cookie(key=CSRF_COOKIE_NAME, path="/")


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a global user identity",
)
def register(
    payload: RegisterRequest,
    request: Request,
    settings: Settings = Depends(get_settings),
    token_service: JwtAccessTokenService = Depends(get_token_service),
    session: Session = Depends(get_db_session),
) -> UserResponse:
    validate_browser_origin(request, settings)
    service = _build_auth_service(session, settings, token_service)
    user = service.register_user(
        email=payload.email,
        full_name=payload.full_name,
        password=payload.password,
        correlation_id=get_correlation_id(request),
    )
    return UserResponse(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        is_active=user.is_active,
        is_platform_super_admin=user.is_platform_super_admin,
        created_at=user.created_at,
    )


@router.post(
    "/login",
    response_model=AuthSessionResponse,
    response_model_exclude_none=True,
    summary="Authenticate user and issue access + rotating refresh tokens",
)
def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    settings: Settings = Depends(get_settings),
    token_service: JwtAccessTokenService = Depends(get_token_service),
    session: Session = Depends(get_db_session),
) -> AuthSessionResponse:
    validate_browser_origin(request, settings)
    service = _build_auth_service(session, settings, token_service)
    result = service.login(
        email=payload.email,
        password=payload.password,
        correlation_id=get_correlation_id(request),
    )
    bearer_mode = _is_bearer_transport(request)
    if not bearer_mode:
        set_auth_cookies(response, settings, result)
    return AuthSessionResponse(
        user=UserResponse(
            id=result.user.id,
            email=result.user.email,
            full_name=result.user.full_name,
            is_active=result.user.is_active,
            is_platform_super_admin=result.user.is_platform_super_admin,
            created_at=result.user.created_at,
        ),
        access_token=result.access_token if bearer_mode else None,
        refresh_token=result.refresh_token if bearer_mode else None,
        active_organization_id=result.active_organization_id,
    )


@router.post(
    "/refresh",
    response_model=AuthSessionResponse,
    response_model_exclude_none=True,
    summary="Rotate refresh token and issue a fresh access token",
)
def refresh(
    request: Request,
    response: Response,
    payload: Optional[RefreshRequest] = Body(default=None),
    settings: Settings = Depends(get_settings),
    token_service: JwtAccessTokenService = Depends(get_token_service),
    session: Session = Depends(get_db_session),
) -> AuthSessionResponse:
    body_token = payload.refresh_token if payload and payload.refresh_token else None
    cookie_token = request.cookies.get(REFRESH_COOKIE_NAME, "").strip() or None
    using_cookie = body_token is None and cookie_token is not None

    validate_cookie_csrf(request, settings, using_cookie=using_cookie)
    raw_refresh_token = body_token or cookie_token
    if not raw_refresh_token:
        from backend.platform.errors.exceptions import AuthenticationError

        raise AuthenticationError(
            "Refresh token is required.", code="INVALID_REFRESH_TOKEN"
        )

    service = _build_auth_service(session, settings, token_service)
    result = service.refresh_session(
        raw_refresh_token=raw_refresh_token,
        correlation_id=get_correlation_id(request),
    )
    bearer_mode = _is_bearer_transport(request) and body_token is not None
    if not bearer_mode:
        set_auth_cookies(response, settings, result)
    return AuthSessionResponse(
        user=UserResponse(
            id=result.user.id,
            email=result.user.email,
            full_name=result.user.full_name,
            is_active=result.user.is_active,
            is_platform_super_admin=result.user.is_platform_super_admin,
            created_at=result.user.created_at,
        ),
        access_token=result.access_token if bearer_mode else None,
        refresh_token=result.refresh_token if bearer_mode else None,
        active_organization_id=result.active_organization_id,
    )


@router.post(
    "/logout",
    response_model=LogoutResponse,
    summary="Revoke active refresh token family and clear authentication cookies",
)
def logout(
    request: Request,
    response: Response,
    payload: Optional[RefreshRequest] = Body(default=None),
    settings: Settings = Depends(get_settings),
    token_service: JwtAccessTokenService = Depends(get_token_service),
    session: Session = Depends(get_db_session),
) -> LogoutResponse:
    body_token = payload.refresh_token if payload and payload.refresh_token else None
    cookie_refresh = request.cookies.get(REFRESH_COOKIE_NAME, "").strip() or None
    cookie_access = request.cookies.get(ACCESS_COOKIE_NAME, "").strip() or None
    bearer_access = _extract_bearer_token(request)
    using_cookie = (
        body_token is None
        and bearer_access is None
        and (cookie_refresh is not None or cookie_access is not None)
    )

    validate_cookie_csrf(request, settings, using_cookie=using_cookie)

    actor_user_id: Optional[str] = None
    session_id: Optional[str] = None
    access_candidate = bearer_access or cookie_access
    if access_candidate:
        try:
            claims = token_service.decode_token(access_candidate)
            actor_user_id = claims.user_id
            session_id = claims.session_id
        except Exception:
            actor_user_id = None
            session_id = None

    service = _build_auth_service(session, settings, token_service)
    service.logout(
        raw_refresh_token=body_token or cookie_refresh,
        actor_user_id=actor_user_id,
        session_id=session_id,
        correlation_id=get_correlation_id(request),
    )
    clear_auth_cookies(response, settings)
    return LogoutResponse()
