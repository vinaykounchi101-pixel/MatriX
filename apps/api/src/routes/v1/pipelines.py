"""Thin HTTP routes for tenant-scoped configurable CRM Pipelines and Stages."""

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.orm import Session

from backend.modules.crm.application.pipeline_service import PipelineService
from backend.platform.authorization import Permission
from backend.platform.context import TenantContext
from src.middleware.auth import (
    AuthenticatedPrincipal,
    get_authenticated_principal,
    get_correlation_id,
    get_db_session,
    require_permission,
)
from src.request_validation.crm_schemas import (
    CreatePipelineRequest,
    CreateStageRequest,
    ReorderStagesRequest,
    UpdatePipelineRequest,
    UpdateStageRequest,
)
from src.response_mapping.crm_schemas import PipelineResponse, PipelineStageResponse

router = APIRouter(prefix="/pipelines", tags=["CRM Pipelines"])


def _to_stage_response(stage) -> PipelineStageResponse:
    return PipelineStageResponse(
        id=stage.id,
        organization_id=stage.organization_id,
        pipeline_id=stage.pipeline_id,
        name=stage.name,
        stage_category=stage.stage_category,
        display_order=stage.display_order,
        required_fields=list(stage.required_fields_json or []),
        requires_lost_reason=stage.requires_lost_reason,
        is_active=stage.is_active,
        deactivated_at=stage.deactivated_at,
        created_at=stage.created_at,
        updated_at=stage.updated_at,
    )


def _to_pipeline_response(item) -> PipelineResponse:
    p = item.pipeline
    return PipelineResponse(
        id=p.id,
        organization_id=p.organization_id,
        name=p.name,
        description=p.description,
        is_default=p.is_default,
        status=p.status,
        archived_at=p.archived_at,
        created_by_user_id=p.created_by_user_id,
        created_at=p.created_at,
        updated_at=p.updated_at,
        stages=[_to_stage_response(s) for s in item.stages],
    )


@router.get(
    "",
    response_model=list[PipelineResponse],
    summary="List organization pipelines and stages (seeds general default if none exist)",
)
def list_pipelines(
    request: Request,
    include_archived: bool = Query(default=False),
    principal: AuthenticatedPrincipal = Depends(get_authenticated_principal),
    tenant_ctx: TenantContext = Depends(require_permission(Permission.CRM_PIPELINES_READ)),
    session: Session = Depends(get_db_session),
) -> list[PipelineResponse]:
    items = PipelineService(session).list_pipelines(
        tenant_ctx,
        include_archived=include_archived,
        actor_user_id=principal.user.id,
        correlation_id=get_correlation_id(request),
    )
    return [_to_pipeline_response(i) for i in items]


@router.post(
    "",
    response_model=PipelineResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a configurable CRM pipeline (Owner/Admin)",
)
def create_pipeline(
    payload: CreatePipelineRequest,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(get_authenticated_principal),
    tenant_ctx: TenantContext = Depends(
        require_permission(Permission.CRM_PIPELINES_MANAGE)
    ),
    session: Session = Depends(get_db_session),
) -> PipelineResponse:
    stages_input = (
        [s.model_dump() for s in payload.stages]
        if payload.stages is not None
        else None
    )
    item = PipelineService(session).create_pipeline(
        tenant_ctx,
        actor_user_id=principal.user.id,
        correlation_id=get_correlation_id(request),
        name=payload.name,
        description=payload.description,
        is_default=bool(payload.is_default),
        stages=stages_input,
    )
    return _to_pipeline_response(item)


@router.get(
    "/{pipeline_id}",
    response_model=PipelineResponse,
    summary="Get a pipeline and its stages by ID",
)
def get_pipeline(
    pipeline_id: str,
    tenant_ctx: TenantContext = Depends(require_permission(Permission.CRM_PIPELINES_READ)),
    session: Session = Depends(get_db_session),
) -> PipelineResponse:
    item = PipelineService(session).get_pipeline(tenant_ctx, pipeline_id=pipeline_id)
    return _to_pipeline_response(item)


@router.patch(
    "/{pipeline_id}",
    response_model=PipelineResponse,
    summary="Update pipeline name, description, or default status (Owner/Admin)",
)
def update_pipeline(
    pipeline_id: str,
    payload: UpdatePipelineRequest,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(get_authenticated_principal),
    tenant_ctx: TenantContext = Depends(
        require_permission(Permission.CRM_PIPELINES_MANAGE)
    ),
    session: Session = Depends(get_db_session),
) -> PipelineResponse:
    item = PipelineService(session).update_pipeline(
        tenant_ctx,
        actor_user_id=principal.user.id,
        correlation_id=get_correlation_id(request),
        pipeline_id=pipeline_id,
        fields_set=set(payload.model_fields_set),
        name=payload.name,
        description=payload.description,
        is_default=payload.is_default,
    )
    return _to_pipeline_response(item)


@router.post(
    "/{pipeline_id}/archive",
    response_model=PipelineResponse,
    summary="Archive an unused non-default pipeline (Owner/Admin)",
)
def archive_pipeline(
    pipeline_id: str,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(get_authenticated_principal),
    tenant_ctx: TenantContext = Depends(
        require_permission(Permission.CRM_PIPELINES_MANAGE)
    ),
    session: Session = Depends(get_db_session),
) -> PipelineResponse:
    item = PipelineService(session).archive_pipeline(
        tenant_ctx,
        actor_user_id=principal.user.id,
        correlation_id=get_correlation_id(request),
        pipeline_id=pipeline_id,
    )
    return _to_pipeline_response(item)


@router.post(
    "/{pipeline_id}/stages",
    response_model=PipelineStageResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Add a stage to an active pipeline (Owner/Admin)",
)
def create_stage(
    pipeline_id: str,
    payload: CreateStageRequest,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(get_authenticated_principal),
    tenant_ctx: TenantContext = Depends(
        require_permission(Permission.CRM_PIPELINES_MANAGE)
    ),
    session: Session = Depends(get_db_session),
) -> PipelineStageResponse:
    stage = PipelineService(session).create_stage(
        tenant_ctx,
        actor_user_id=principal.user.id,
        correlation_id=get_correlation_id(request),
        pipeline_id=pipeline_id,
        name=payload.name,
        stage_category=payload.stage_category,
        display_order=payload.display_order,
        required_fields=payload.required_fields,
        requires_lost_reason=bool(payload.requires_lost_reason),
    )
    return _to_stage_response(stage)


@router.patch(
    "/{pipeline_id}/stages/{stage_id}",
    response_model=PipelineStageResponse,
    summary="Update stage label, category, required fields, or lost-reason setting (Owner/Admin)",
)
def update_stage(
    pipeline_id: str,
    stage_id: str,
    payload: UpdateStageRequest,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(get_authenticated_principal),
    tenant_ctx: TenantContext = Depends(
        require_permission(Permission.CRM_PIPELINES_MANAGE)
    ),
    session: Session = Depends(get_db_session),
) -> PipelineStageResponse:
    stage = PipelineService(session).update_stage(
        tenant_ctx,
        actor_user_id=principal.user.id,
        correlation_id=get_correlation_id(request),
        pipeline_id=pipeline_id,
        stage_id=stage_id,
        fields_set=set(payload.model_fields_set),
        name=payload.name,
        stage_category=payload.stage_category,
        required_fields=payload.required_fields,
        requires_lost_reason=payload.requires_lost_reason,
    )
    return _to_stage_response(stage)


@router.post(
    "/{pipeline_id}/stages/reorder",
    response_model=list[PipelineStageResponse],
    summary="Reorder active stages in a pipeline without altering stage IDs (Owner/Admin)",
)
def reorder_stages(
    pipeline_id: str,
    payload: ReorderStagesRequest,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(get_authenticated_principal),
    tenant_ctx: TenantContext = Depends(
        require_permission(Permission.CRM_PIPELINES_MANAGE)
    ),
    session: Session = Depends(get_db_session),
) -> list[PipelineStageResponse]:
    stages = PipelineService(session).reorder_stages(
        tenant_ctx,
        actor_user_id=principal.user.id,
        correlation_id=get_correlation_id(request),
        pipeline_id=pipeline_id,
        stage_ids=payload.stage_ids,
    )
    return [_to_stage_response(s) for s in stages]


@router.post(
    "/{pipeline_id}/stages/{stage_id}/deactivate",
    response_model=PipelineStageResponse,
    summary="Deactivate a stage with no active opportunities while retaining history (Owner/Admin)",
)
def deactivate_stage(
    pipeline_id: str,
    stage_id: str,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(get_authenticated_principal),
    tenant_ctx: TenantContext = Depends(
        require_permission(Permission.CRM_PIPELINES_MANAGE)
    ),
    session: Session = Depends(get_db_session),
) -> PipelineStageResponse:
    stage = PipelineService(session).deactivate_stage(
        tenant_ctx,
        actor_user_id=principal.user.id,
        correlation_id=get_correlation_id(request),
        pipeline_id=pipeline_id,
        stage_id=stage_id,
    )
    return _to_stage_response(stage)


@router.post(
    "/{pipeline_id}/stages/{stage_id}/reactivate",
    response_model=PipelineStageResponse,
    summary="Reactivate a previously deactivated pipeline stage (Owner/Admin)",
)
def reactivate_stage(
    pipeline_id: str,
    stage_id: str,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(get_authenticated_principal),
    tenant_ctx: TenantContext = Depends(
        require_permission(Permission.CRM_PIPELINES_MANAGE)
    ),
    session: Session = Depends(get_db_session),
) -> PipelineStageResponse:
    stage = PipelineService(session).reactivate_stage(
        tenant_ctx,
        actor_user_id=principal.user.id,
        correlation_id=get_correlation_id(request),
        pipeline_id=pipeline_id,
        stage_id=stage_id,
    )
    return _to_stage_response(stage)
