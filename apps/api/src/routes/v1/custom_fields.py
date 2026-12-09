"""Thin HTTP routes for tenant-scoped CRM custom field definitions."""

from typing import Optional

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.orm import Session

from backend.modules.crm.application.custom_field_service import CustomFieldService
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
    CreateCustomFieldDefinitionRequest,
    UpdateCustomFieldDefinitionRequest,
)
from src.response_mapping.crm_schemas import CustomFieldDefinitionResponse

router = APIRouter(prefix="/custom-fields", tags=["CRM Custom Fields"])


def _to_definition_response(definition) -> CustomFieldDefinitionResponse:
    return CustomFieldDefinitionResponse(
        id=definition.id,
        organization_id=definition.organization_id,
        entity_type=definition.entity_type,
        field_key=definition.field_key,
        label=definition.label,
        field_type=definition.field_type,
        is_required=definition.is_required,
        options=definition.options_json,
        status=definition.status,
        archived_at=definition.archived_at,
        created_at=definition.created_at,
        updated_at=definition.updated_at,
    )


@router.post(
    "",
    response_model=CustomFieldDefinitionResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a tenant-scoped custom field definition",
)
def create_custom_field_definition(
    payload: CreateCustomFieldDefinitionRequest,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(get_authenticated_principal),
    tenant_ctx: TenantContext = Depends(require_permission(Permission.CRM_FIELDS_MANAGE)),
    session: Session = Depends(get_db_session),
) -> CustomFieldDefinitionResponse:
    definition = CustomFieldService(session).create_definition(
        tenant_ctx,
        actor_user_id=principal.user.id,
        correlation_id=get_correlation_id(request),
        entity_type=payload.entity_type,
        field_key=payload.field_key,
        label=payload.label,
        field_type=payload.field_type,
        is_required=payload.is_required,
        options=payload.options,
    )
    return _to_definition_response(definition)


@router.get(
    "",
    response_model=list[CustomFieldDefinitionResponse],
    summary="List custom field definitions for the active organization",
)
def list_custom_field_definitions(
    entity_type: Optional[str] = Query(default=None),
    include_archived: bool = Query(default=False),
    tenant_ctx: TenantContext = Depends(require_permission(Permission.CRM_FIELDS_READ)),
    session: Session = Depends(get_db_session),
) -> list[CustomFieldDefinitionResponse]:
    defs = CustomFieldService(session).list_definitions(
        tenant_ctx,
        entity_type=entity_type,
        include_archived=include_archived,
    )
    return [_to_definition_response(d) for d in defs]


@router.get(
    "/{definition_id}",
    response_model=CustomFieldDefinitionResponse,
    summary="Get a custom field definition by ID",
)
def get_custom_field_definition(
    definition_id: str,
    tenant_ctx: TenantContext = Depends(require_permission(Permission.CRM_FIELDS_READ)),
    session: Session = Depends(get_db_session),
) -> CustomFieldDefinitionResponse:
    definition = CustomFieldService(session).get_definition(
        tenant_ctx, definition_id=definition_id
    )
    return _to_definition_response(definition)


@router.patch(
    "/{definition_id}",
    response_model=CustomFieldDefinitionResponse,
    summary="Update a custom field definition",
)
def update_custom_field_definition(
    definition_id: str,
    payload: UpdateCustomFieldDefinitionRequest,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(get_authenticated_principal),
    tenant_ctx: TenantContext = Depends(require_permission(Permission.CRM_FIELDS_MANAGE)),
    session: Session = Depends(get_db_session),
) -> CustomFieldDefinitionResponse:
    definition = CustomFieldService(session).update_definition(
        tenant_ctx,
        actor_user_id=principal.user.id,
        correlation_id=get_correlation_id(request),
        definition_id=definition_id,
        label=payload.label,
        is_required=payload.is_required,
        options=payload.options,
    )
    return _to_definition_response(definition)


@router.post(
    "/{definition_id}/archive",
    response_model=CustomFieldDefinitionResponse,
    summary="Archive a custom field definition without deleting historical values",
)
def archive_custom_field_definition(
    definition_id: str,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(get_authenticated_principal),
    tenant_ctx: TenantContext = Depends(require_permission(Permission.CRM_FIELDS_MANAGE)),
    session: Session = Depends(get_db_session),
) -> CustomFieldDefinitionResponse:
    definition = CustomFieldService(session).archive_definition(
        tenant_ctx,
        actor_user_id=principal.user.id,
        correlation_id=get_correlation_id(request),
        definition_id=definition_id,
    )
    return _to_definition_response(definition)
