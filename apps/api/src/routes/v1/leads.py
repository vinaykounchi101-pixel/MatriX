"""Thin HTTP routes for tenant-scoped CRM Leads and Lead audit history."""

from typing import Optional

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.orm import Session

from backend.modules.crm.application.lead_service import LeadService
from backend.platform.authorization import Permission
from backend.platform.context import TenantContext
from backend.platform.observability.logging import _redact_mapping
from src.middleware.auth import (
    AuthenticatedPrincipal,
    get_authenticated_principal,
    get_correlation_id,
    get_db_session,
    require_permission,
)
from src.request_validation.crm_schemas import CreateLeadRequest, UpdateLeadRequest
from src.response_mapping.crm_schemas import (
    LeadHistoryEventResponse,
    LeadListResponse,
    LeadResponse,
)

router = APIRouter(prefix="/leads", tags=["CRM Leads"])


def _to_lead_response(item) -> LeadResponse:
    lead = item.lead
    return LeadResponse(
        id=lead.id,
        organization_id=lead.organization_id,
        first_name=lead.first_name,
        last_name=lead.last_name,
        display_name=lead.display_name,
        company_name=lead.company_name,
        email=lead.email,
        phone=lead.phone,
        alternate_phone=lead.alternate_phone,
        website=lead.website,
        industry=lead.industry,
        source=lead.source,
        lead_status=lead.lead_status,
        description=lead.description,
        owner_membership_id=lead.owner_membership_id,
        assigned_team_id=lead.assigned_team_id,
        status=lead.status,
        archived_at=lead.archived_at,
        created_by_user_id=lead.created_by_user_id,
        created_at=lead.created_at,
        updated_at=lead.updated_at,
        custom_fields=item.custom_fields,
    )


@router.post(
    "",
    response_model=LeadResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a tenant-scoped CRM lead",
)
def create_lead(
    payload: CreateLeadRequest,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(get_authenticated_principal),
    tenant_ctx: TenantContext = Depends(require_permission(Permission.CRM_WRITE)),
    session: Session = Depends(get_db_session),
) -> LeadResponse:
    kwargs: dict = {}
    if "owner_membership_id" in payload.model_fields_set:
        kwargs["owner_membership_id"] = payload.owner_membership_id
    if "assigned_team_id" in payload.model_fields_set:
        kwargs["assigned_team_id"] = payload.assigned_team_id
    item = LeadService(session).create_lead(
        tenant_ctx,
        actor_user_id=principal.user.id,
        correlation_id=get_correlation_id(request),
        first_name=payload.first_name,
        last_name=payload.last_name,
        display_name=payload.display_name,
        company_name=payload.company_name,
        email=payload.email,
        phone=payload.phone,
        alternate_phone=payload.alternate_phone,
        website=payload.website,
        industry=payload.industry,
        source=payload.source,
        lead_status=payload.lead_status,
        description=payload.description,
        custom_fields=payload.custom_fields,
        **kwargs,
    )
    return _to_lead_response(item)


@router.get(
    "",
    response_model=LeadListResponse,
    summary="List visible CRM leads in the active organization",
)
def list_leads(
    record_status: str = Query(
        default="active", alias="status", pattern="^(active|archived|all)$"
    ),
    lead_status: Optional[str] = Query(default=None, max_length=32),
    source: Optional[str] = Query(default=None, max_length=64),
    owner_membership_id: Optional[str] = Query(default=None, max_length=64),
    assigned_team_id: Optional[str] = Query(default=None, max_length=64),
    search: Optional[str] = Query(default=None, max_length=150),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    tenant_ctx: TenantContext = Depends(require_permission(Permission.CRM_READ)),
    session: Session = Depends(get_db_session),
) -> LeadListResponse:
    items, total = LeadService(session).list_leads(
        tenant_ctx,
        status=record_status,
        lead_status=lead_status,
        source=source,
        owner_membership_id=owner_membership_id,
        assigned_team_id=assigned_team_id,
        search=search,
        limit=limit,
        offset=offset,
    )
    return LeadListResponse(
        items=[_to_lead_response(i) for i in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/{lead_id}",
    response_model=LeadResponse,
    summary="Get a visible CRM lead by ID",
)
def get_lead(
    lead_id: str,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(get_authenticated_principal),
    tenant_ctx: TenantContext = Depends(require_permission(Permission.CRM_READ)),
    session: Session = Depends(get_db_session),
) -> LeadResponse:
    item = LeadService(session).get_lead(
        tenant_ctx,
        actor_user_id=principal.user.id,
        correlation_id=get_correlation_id(request),
        lead_id=lead_id,
    )
    return _to_lead_response(item)


@router.patch(
    "/{lead_id}",
    response_model=LeadResponse,
    summary="Update a visible CRM lead",
)
def update_lead(
    lead_id: str,
    payload: UpdateLeadRequest,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(get_authenticated_principal),
    tenant_ctx: TenantContext = Depends(require_permission(Permission.CRM_WRITE)),
    session: Session = Depends(get_db_session),
) -> LeadResponse:
    item = LeadService(session).update_lead(
        tenant_ctx,
        actor_user_id=principal.user.id,
        correlation_id=get_correlation_id(request),
        lead_id=lead_id,
        fields_set=set(payload.model_fields_set),
        first_name=payload.first_name,
        last_name=payload.last_name,
        display_name=payload.display_name,
        company_name=payload.company_name,
        email=payload.email,
        phone=payload.phone,
        alternate_phone=payload.alternate_phone,
        website=payload.website,
        industry=payload.industry,
        source=payload.source,
        lead_status=payload.lead_status,
        description=payload.description,
        owner_membership_id=payload.owner_membership_id,
        assigned_team_id=payload.assigned_team_id,
        custom_fields=payload.custom_fields,
    )
    return _to_lead_response(item)


@router.post(
    "/{lead_id}/archive",
    response_model=LeadResponse,
    summary="Archive a visible CRM lead without deleting audit or custom-field history",
)
def archive_lead(
    lead_id: str,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(get_authenticated_principal),
    tenant_ctx: TenantContext = Depends(require_permission(Permission.CRM_ARCHIVE)),
    session: Session = Depends(get_db_session),
) -> LeadResponse:
    item = LeadService(session).archive_lead(
        tenant_ctx,
        actor_user_id=principal.user.id,
        correlation_id=get_correlation_id(request),
        lead_id=lead_id,
    )
    return _to_lead_response(item)


@router.get(
    "/{lead_id}/history",
    response_model=list[LeadHistoryEventResponse],
    summary="List ownership, team assignment, and lifecycle audit events for a visible lead",
)
def list_lead_history(
    lead_id: str,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(get_authenticated_principal),
    tenant_ctx: TenantContext = Depends(require_permission(Permission.CRM_READ)),
    session: Session = Depends(get_db_session),
) -> list[LeadHistoryEventResponse]:
    events = LeadService(session).list_lead_history(
        tenant_ctx,
        actor_user_id=principal.user.id,
        correlation_id=get_correlation_id(request),
        lead_id=lead_id,
    )
    return [
        LeadHistoryEventResponse(
            id=ev.id,
            event_type=ev.event_type,
            actor_user_id=ev.actor_user_id,
            outcome=ev.outcome,
            correlation_id=ev.correlation_id,
            metadata=_redact_mapping(ev.metadata_json or {}),
            created_at=ev.created_at,
        )
        for ev in events
    ]
