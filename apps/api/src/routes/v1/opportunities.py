"""Thin HTTP routes for tenant-scoped CRM Opportunities, stage transitions, and history."""

from typing import Optional

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.orm import Session

from backend.modules.crm.application.opportunity_service import OpportunityService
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
from src.request_validation.crm_schemas import (
    CreateOpportunityRequest,
    TransitionOpportunityStageRequest,
    UpdateOpportunityRequest,
)
from src.response_mapping.crm_schemas import (
    OpportunityHistoryEventResponse,
    OpportunityListResponse,
    OpportunityResponse,
)

router = APIRouter(prefix="/opportunities", tags=["CRM Opportunities"])


def _to_opportunity_response(item) -> OpportunityResponse:
    opp = item.opportunity
    return OpportunityResponse(
        id=opp.id,
        organization_id=opp.organization_id,
        title=opp.title,
        description=opp.description,
        pipeline_id=opp.pipeline_id,
        pipeline_name=item.pipeline_name,
        stage_id=opp.stage_id,
        stage_name=item.stage_name,
        stage_category=item.stage_category,
        amount=str(opp.amount) if opp.amount is not None else None,
        currency_code=opp.currency_code,
        expected_close_date=opp.expected_close_date,
        lost_reason=opp.lost_reason,
        closed_at=opp.closed_at,
        owner_membership_id=opp.owner_membership_id,
        assigned_team_id=opp.assigned_team_id,
        account_id=opp.account_id,
        contact_id=opp.contact_id,
        lead_id=opp.lead_id,
        status=opp.status,
        archived_at=opp.archived_at,
        created_by_user_id=opp.created_by_user_id,
        created_at=opp.created_at,
        updated_at=opp.updated_at,
        custom_fields=item.custom_fields,
    )


@router.post(
    "",
    response_model=OpportunityResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a tenant-scoped CRM opportunity",
)
def create_opportunity(
    payload: CreateOpportunityRequest,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(get_authenticated_principal),
    tenant_ctx: TenantContext = Depends(require_permission(Permission.CRM_WRITE)),
    session: Session = Depends(get_db_session),
) -> OpportunityResponse:
    kwargs: dict = {}
    if "owner_membership_id" in payload.model_fields_set:
        kwargs["owner_membership_id"] = payload.owner_membership_id
    if "assigned_team_id" in payload.model_fields_set:
        kwargs["assigned_team_id"] = payload.assigned_team_id
    item = OpportunityService(session).create_opportunity(
        tenant_ctx,
        actor_user_id=principal.user.id,
        correlation_id=get_correlation_id(request),
        title=payload.title,
        description=payload.description,
        pipeline_id=payload.pipeline_id,
        stage_id=payload.stage_id,
        amount=payload.amount,
        currency_code=payload.currency_code,
        expected_close_date=payload.expected_close_date,
        lost_reason=payload.lost_reason,
        account_id=payload.account_id,
        contact_id=payload.contact_id,
        lead_id=payload.lead_id,
        custom_fields=payload.custom_fields,
        **kwargs,
    )
    return _to_opportunity_response(item)


@router.get(
    "",
    response_model=OpportunityListResponse,
    summary="List visible CRM opportunities in the active organization",
)
def list_opportunities(
    record_status: str = Query(
        default="active", alias="status", pattern="^(active|archived|all)$"
    ),
    pipeline_id: Optional[str] = Query(default=None, max_length=64),
    stage_id: Optional[str] = Query(default=None, max_length=64),
    owner_membership_id: Optional[str] = Query(default=None, max_length=64),
    assigned_team_id: Optional[str] = Query(default=None, max_length=64),
    account_id: Optional[str] = Query(default=None, max_length=64),
    contact_id: Optional[str] = Query(default=None, max_length=64),
    lead_id: Optional[str] = Query(default=None, max_length=64),
    search: Optional[str] = Query(default=None, max_length=150),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    tenant_ctx: TenantContext = Depends(require_permission(Permission.CRM_READ)),
    session: Session = Depends(get_db_session),
) -> OpportunityListResponse:
    items, total = OpportunityService(session).list_opportunities(
        tenant_ctx,
        status=record_status,
        pipeline_id=pipeline_id,
        stage_id=stage_id,
        owner_membership_id=owner_membership_id,
        assigned_team_id=assigned_team_id,
        account_id=account_id,
        contact_id=contact_id,
        lead_id=lead_id,
        search=search,
        limit=limit,
        offset=offset,
    )
    return OpportunityListResponse(
        items=[_to_opportunity_response(i) for i in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/{opportunity_id}",
    response_model=OpportunityResponse,
    summary="Get a visible CRM opportunity by ID",
)
def get_opportunity(
    opportunity_id: str,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(get_authenticated_principal),
    tenant_ctx: TenantContext = Depends(require_permission(Permission.CRM_READ)),
    session: Session = Depends(get_db_session),
) -> OpportunityResponse:
    item = OpportunityService(session).get_opportunity(
        tenant_ctx,
        actor_user_id=principal.user.id,
        correlation_id=get_correlation_id(request),
        opportunity_id=opportunity_id,
    )
    return _to_opportunity_response(item)


@router.patch(
    "/{opportunity_id}",
    response_model=OpportunityResponse,
    summary="Update a visible CRM opportunity",
)
def update_opportunity(
    opportunity_id: str,
    payload: UpdateOpportunityRequest,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(get_authenticated_principal),
    tenant_ctx: TenantContext = Depends(require_permission(Permission.CRM_WRITE)),
    session: Session = Depends(get_db_session),
) -> OpportunityResponse:
    item = OpportunityService(session).update_opportunity(
        tenant_ctx,
        actor_user_id=principal.user.id,
        correlation_id=get_correlation_id(request),
        opportunity_id=opportunity_id,
        fields_set=set(payload.model_fields_set),
        title=payload.title,
        description=payload.description,
        pipeline_id=payload.pipeline_id,
        stage_id=payload.stage_id,
        amount=payload.amount,
        currency_code=payload.currency_code,
        expected_close_date=payload.expected_close_date,
        lost_reason=payload.lost_reason,
        owner_membership_id=payload.owner_membership_id,
        assigned_team_id=payload.assigned_team_id,
        account_id=payload.account_id,
        contact_id=payload.contact_id,
        lead_id=payload.lead_id,
        custom_fields=payload.custom_fields,
    )
    return _to_opportunity_response(item)


@router.post(
    "/{opportunity_id}/transition",
    response_model=OpportunityResponse,
    summary="Transition an opportunity to a validated pipeline stage",
)
def transition_opportunity_stage(
    opportunity_id: str,
    payload: TransitionOpportunityStageRequest,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(get_authenticated_principal),
    tenant_ctx: TenantContext = Depends(require_permission(Permission.CRM_WRITE)),
    session: Session = Depends(get_db_session),
) -> OpportunityResponse:
    item = OpportunityService(session).transition_stage(
        tenant_ctx,
        actor_user_id=principal.user.id,
        correlation_id=get_correlation_id(request),
        opportunity_id=opportunity_id,
        stage_id=payload.stage_id,
        pipeline_id=payload.pipeline_id,
        fields_set=set(payload.model_fields_set),
        amount=payload.amount,
        currency_code=payload.currency_code,
        expected_close_date=payload.expected_close_date,
        lost_reason=payload.lost_reason,
        description=payload.description,
        custom_fields=payload.custom_fields,
    )
    return _to_opportunity_response(item)


@router.post(
    "/{opportunity_id}/archive",
    response_model=OpportunityResponse,
    summary="Archive a visible CRM opportunity without deleting custom fields or stage history",
)
def archive_opportunity(
    opportunity_id: str,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(get_authenticated_principal),
    tenant_ctx: TenantContext = Depends(require_permission(Permission.CRM_ARCHIVE)),
    session: Session = Depends(get_db_session),
) -> OpportunityResponse:
    item = OpportunityService(session).archive_opportunity(
        tenant_ctx,
        actor_user_id=principal.user.id,
        correlation_id=get_correlation_id(request),
        opportunity_id=opportunity_id,
    )
    return _to_opportunity_response(item)


@router.get(
    "/{opportunity_id}/history",
    response_model=list[OpportunityHistoryEventResponse],
    summary="List stage transitions, ownership changes, and lifecycle events for a visible opportunity",
)
def list_opportunity_history(
    opportunity_id: str,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(get_authenticated_principal),
    tenant_ctx: TenantContext = Depends(require_permission(Permission.CRM_READ)),
    session: Session = Depends(get_db_session),
) -> list[OpportunityHistoryEventResponse]:
    events = OpportunityService(session).list_opportunity_history(
        tenant_ctx,
        actor_user_id=principal.user.id,
        correlation_id=get_correlation_id(request),
        opportunity_id=opportunity_id,
    )
    return [
        OpportunityHistoryEventResponse(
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
