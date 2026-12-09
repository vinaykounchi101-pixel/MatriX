"""Thin HTTP routes for tenant-scoped organization and membership operations."""

from typing import Optional

from fastapi import APIRouter, Depends, Query, Request, Response, status
from sqlalchemy.orm import Session

from backend.modules.audit.adapters.audit_repository import SqlAlchemyAuditRepository
from backend.modules.crm.application.duplicate_rule_service import DuplicateRuleService
from backend.modules.identity_access.domain.tokens import JwtAccessTokenService
from backend.modules.organization.application.organization_service import (
    OrganizationService,
)
from backend.platform.authorization import Permission, permissions_for_role
from backend.platform.context import TenantContext
from backend.platform.observability.logging import _redact_mapping
from src.config.settings import Settings
from src.middleware.auth import (
    ACCESS_COOKIE_NAME,
    AuthenticatedPrincipal,
    REFRESH_COOKIE_NAME,
    get_authenticated_principal,
    get_correlation_id,
    get_db_session,
    get_settings,
    get_token_service,
    require_permission,
)
from src.request_validation.organization_schemas import (
    AddMemberRequest,
    CreateOrganizationRequest,
    SwitchOrganizationRequest,
    UpdateDuplicateRulesRequest,
    UpdateMemberRequest,
    UpdateOrganizationRequest,
)
from src.response_mapping.organization_schemas import (
    DuplicateRuleResponse,
    OrganizationAuditEventResponse,
    OrganizationAuditListResponse,
    OrganizationDuplicateRulesResponse,
    OrganizationListItemResponse,
    OrganizationMemberResponse,
    OrganizationResponse,
    SwitchOrganizationResponse,
)

router = APIRouter(prefix="/organizations", tags=["Organizations"])


def _to_org_response(org) -> OrganizationResponse:
    return OrganizationResponse(
        id=org.id,
        name=org.name,
        slug=org.slug,
        industry_key=org.industry_key,
        status=org.status,
        owner_user_id=org.owner_user_id,
        created_at=org.created_at,
    )


@router.post(
    "",
    response_model=OrganizationResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new organization and initial owner membership atomically",
)
def create_organization(
    payload: CreateOrganizationRequest,
    request: Request,
    response: Response,
    principal: AuthenticatedPrincipal = Depends(get_authenticated_principal),
    settings: Settings = Depends(get_settings),
    token_service: JwtAccessTokenService = Depends(get_token_service),
    session: Session = Depends(get_db_session),
) -> OrganizationResponse:
    service = OrganizationService(session, token_service=token_service)
    org, _membership = service.create_organization(
        owner_user=principal.user,
        name=payload.name,
        slug=payload.slug,
        industry_key=payload.industry_key,
        correlation_id=get_correlation_id(request),
    )

    if principal.auth_via_cookie:
        # Automatically switch cookie context if user previously had no active org.
        if principal.claims.active_organization_id is None:
            switched = service.switch_organization(
                user=principal.user,
                target_organization_id=org.id,
                session_id=principal.claims.session_id,
                raw_refresh_token=request.cookies.get(REFRESH_COOKIE_NAME),
                correlation_id=get_correlation_id(request),
            )
            secure = settings.AUTH_COOKIE_SECURE or settings.APP_ENV in {
                "staging",
                "production",
            }
            response.set_cookie(
                key=ACCESS_COOKIE_NAME,
                value=switched.access_token,
                httponly=True,
                secure=secure,
                samesite=settings.AUTH_COOKIE_SAMESITE,
                path="/",
                max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
            )

    return _to_org_response(org)


@router.get(
    "",
    response_model=list[OrganizationListItemResponse],
    summary="List organizations where the authenticated user holds an active membership",
)
def list_organizations(
    principal: AuthenticatedPrincipal = Depends(get_authenticated_principal),
    session: Session = Depends(get_db_session),
) -> list[OrganizationListItemResponse]:
    service = OrganizationService(session)
    items = service.list_for_user(user_id=principal.user.id)
    return [
        OrganizationListItemResponse(
            organization=_to_org_response(org),
            membership_id=membership.id,
            role_code=membership.role_code,
            membership_status=membership.status,
            permissions=sorted(permissions_for_role(membership.role_code)),
        )
        for org, membership in items
    ]


@router.post(
    "/switch",
    response_model=SwitchOrganizationResponse,
    response_model_exclude_none=True,
    summary="Validate membership and switch active organization context",
)
def switch_organization(
    payload: SwitchOrganizationRequest,
    request: Request,
    response: Response,
    principal: AuthenticatedPrincipal = Depends(get_authenticated_principal),
    settings: Settings = Depends(get_settings),
    token_service: JwtAccessTokenService = Depends(get_token_service),
    session: Session = Depends(get_db_session),
) -> SwitchOrganizationResponse:
    service = OrganizationService(session, token_service=token_service)
    result = service.switch_organization(
        user=principal.user,
        target_organization_id=payload.organization_id,
        session_id=principal.claims.session_id,
        raw_refresh_token=request.cookies.get(REFRESH_COOKIE_NAME),
        correlation_id=get_correlation_id(request),
    )
    if principal.auth_via_cookie:
        secure = settings.AUTH_COOKIE_SECURE or settings.APP_ENV in {
            "staging",
            "production",
        }
        response.set_cookie(
            key=ACCESS_COOKIE_NAME,
            value=result.access_token,
            httponly=True,
            secure=secure,
            samesite=settings.AUTH_COOKIE_SAMESITE,
            path="/",
            max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        )
    return SwitchOrganizationResponse(
        organization=_to_org_response(result.organization),
        membership_id=result.membership.id,
        role_code=result.membership.role_code,
        permissions=sorted(result.permissions),
        access_token=None if principal.auth_via_cookie else result.access_token,
    )


@router.get(
    "/{organization_id}",
    response_model=OrganizationResponse,
    summary="Read organization profile within verified tenant scope",
)
def get_organization(
    tenant_ctx: TenantContext = Depends(require_permission(Permission.ORG_READ)),
    session: Session = Depends(get_db_session),
) -> OrganizationResponse:
    org = OrganizationService(session).get_organization(tenant_ctx=tenant_ctx)
    return _to_org_response(org)


@router.patch(
    "/{organization_id}",
    response_model=OrganizationResponse,
    summary="Update organization profile (Owner/Admin only)",
)
def update_organization(
    payload: UpdateOrganizationRequest,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(get_authenticated_principal),
    tenant_ctx: TenantContext = Depends(require_permission(Permission.ORG_UPDATE)),
    session: Session = Depends(get_db_session),
) -> OrganizationResponse:
    org = OrganizationService(session).update_organization(
        tenant_ctx=tenant_ctx,
        actor_user_id=principal.user.id,
        name=payload.name,
        industry_key=payload.industry_key,
        correlation_id=get_correlation_id(request),
    )
    return _to_org_response(org)


@router.get(
    "/{organization_id}/members",
    response_model=list[OrganizationMemberResponse],
    summary="List organization members (Owner/Admin/Manager)",
)
def list_members(
    tenant_ctx: TenantContext = Depends(require_permission(Permission.ORG_MEMBERS_READ)),
    session: Session = Depends(get_db_session),
) -> list[OrganizationMemberResponse]:
    views = OrganizationService(session).list_members(tenant_ctx=tenant_ctx)
    return [
        OrganizationMemberResponse(
            membership_id=view.membership.id,
            organization_id=view.membership.organization_id,
            user_id=view.user.id,
            email=view.user.email,
            full_name=view.user.full_name,
            role_code=view.membership.role_code,
            status=view.membership.status,
            created_at=view.membership.created_at,
        )
        for view in views
    ]


@router.post(
    "/{organization_id}/members",
    response_model=OrganizationMemberResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Add an existing registered user to the organization (Owner/Admin)",
)
def add_member(
    payload: AddMemberRequest,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(get_authenticated_principal),
    tenant_ctx: TenantContext = Depends(
        require_permission(Permission.ORG_MEMBERS_MANAGE)
    ),
    session: Session = Depends(get_db_session),
) -> OrganizationMemberResponse:
    view = OrganizationService(session).add_member(
        tenant_ctx=tenant_ctx,
        actor_user_id=principal.user.id,
        email=payload.email,
        role_code=payload.role_code.value,
        correlation_id=get_correlation_id(request),
    )
    return OrganizationMemberResponse(
        membership_id=view.membership.id,
        organization_id=view.membership.organization_id,
        user_id=view.user.id,
        email=view.user.email,
        full_name=view.user.full_name,
        role_code=view.membership.role_code,
        status=view.membership.status,
        created_at=view.membership.created_at,
    )


@router.patch(
    "/{organization_id}/members/{membership_id}",
    response_model=OrganizationMemberResponse,
    summary="Update member role or status (Owner/Admin; protects last active owner)",
)
def update_member(
    membership_id: str,
    payload: UpdateMemberRequest,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(get_authenticated_principal),
    tenant_ctx: TenantContext = Depends(
        require_permission(Permission.ORG_MEMBERS_MANAGE)
    ),
    session: Session = Depends(get_db_session),
) -> OrganizationMemberResponse:
    view = OrganizationService(session).update_member(
        tenant_ctx=tenant_ctx,
        actor_user_id=principal.user.id,
        membership_id=membership_id,
        role_code=payload.role_code.value if payload.role_code is not None else None,
        status=payload.status,
        correlation_id=get_correlation_id(request),
    )
    return OrganizationMemberResponse(
        membership_id=view.membership.id,
        organization_id=view.membership.organization_id,
        user_id=view.user.id,
        email=view.user.email,
        full_name=view.user.full_name,
        role_code=view.membership.role_code,
        status=view.membership.status,
        created_at=view.membership.created_at,
    )


@router.get(
    "/{organization_id}/audit-events",
    response_model=OrganizationAuditListResponse,
    summary="List redacted tenant-scoped audit events (Owner/Admin/Auditor)",
)
def list_organization_audit_events(
    event_type: Optional[str] = Query(default=None, max_length=80),
    target_type: Optional[str] = Query(default=None, max_length=64),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    tenant_ctx: TenantContext = Depends(require_permission(Permission.ORG_AUDIT_READ)),
    session: Session = Depends(get_db_session),
) -> OrganizationAuditListResponse:
    events, total = SqlAlchemyAuditRepository(session).list_for_organization(
        organization_id=tenant_ctx.organization_id,
        event_type=event_type,
        target_type=target_type,
        limit=limit,
        offset=offset,
    )
    return OrganizationAuditListResponse(
        items=[
            OrganizationAuditEventResponse(
                id=ev.id,
                event_type=ev.event_type,
                actor_user_id=ev.actor_user_id,
                target_type=ev.target_type,
                target_id=ev.target_id,
                outcome=ev.outcome,
                correlation_id=ev.correlation_id,
                metadata=_redact_mapping(ev.metadata_json or {}),
                created_at=ev.created_at,
            )
            for ev in events
        ],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/{organization_id}/duplicate-rules",
    response_model=OrganizationDuplicateRulesResponse,
    summary="List organization CRM duplicate-prevention rules (Owner/Admin)",
)
def get_organization_duplicate_rules(
    tenant_ctx: TenantContext = Depends(
        require_permission(Permission.CRM_DUPLICATE_RULES_READ)
    ),
    session: Session = Depends(get_db_session),
) -> OrganizationDuplicateRulesResponse:
    rules = DuplicateRuleService(session).get_rules(tenant_ctx)
    return OrganizationDuplicateRulesResponse(
        organization_id=tenant_ctx.organization_id,
        rules=[
            DuplicateRuleResponse(
                entity_type=r.entity_type,
                match_field=r.match_field,
                is_enabled=r.is_enabled,
                default_enabled=r.default_enabled,
                is_mandatory=r.is_mandatory,
                updated_at=r.updated_at,
            )
            for r in rules
        ],
    )


@router.patch(
    "/{organization_id}/duplicate-rules",
    response_model=OrganizationDuplicateRulesResponse,
    summary="Update organization CRM duplicate-prevention rules (Owner/Admin)",
)
def update_organization_duplicate_rules(
    payload: UpdateDuplicateRulesRequest,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(get_authenticated_principal),
    tenant_ctx: TenantContext = Depends(
        require_permission(Permission.CRM_DUPLICATE_RULES_MANAGE)
    ),
    session: Session = Depends(get_db_session),
) -> OrganizationDuplicateRulesResponse:
    rules = DuplicateRuleService(session).update_rules(
        tenant_ctx,
        actor_user_id=principal.user.id,
        correlation_id=get_correlation_id(request),
        updates=[
            (item.entity_type, item.match_field, bool(item.is_enabled))
            for item in payload.rules
        ],
    )
    return OrganizationDuplicateRulesResponse(
        organization_id=tenant_ctx.organization_id,
        rules=[
            DuplicateRuleResponse(
                entity_type=r.entity_type,
                match_field=r.match_field,
                is_enabled=r.is_enabled,
                default_enabled=r.default_enabled,
                is_mandatory=r.is_mandatory,
                updated_at=r.updated_at,
            )
            for r in rules
        ],
    )
