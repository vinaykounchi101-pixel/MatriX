"""Thin HTTP routes for tenant-scoped CRM Contacts."""

from typing import Optional

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.orm import Session

from backend.modules.crm.application.crm_service import CrmService
from backend.platform.authorization import Permission
from backend.platform.context import TenantContext
from src.middleware.auth import (
    AuthenticatedPrincipal,
    get_authenticated_principal,
    get_correlation_id,
    get_db_session,
    require_permission,
)
from src.request_validation.crm_schemas import CreateContactRequest, UpdateContactRequest
from src.response_mapping.crm_schemas import (
    AccountContactResponse,
    ContactListResponse,
    ContactResponse,
)

router = APIRouter(prefix="/contacts", tags=["CRM Contacts"])


def _to_contact_response(item) -> ContactResponse:
    c = item.contact
    return ContactResponse(
        id=c.id,
        organization_id=c.organization_id,
        first_name=c.first_name,
        last_name=c.last_name,
        display_name=c.display_name,
        email=c.email,
        phone=c.phone,
        alternate_phone=c.alternate_phone,
        description=c.description,
        owner_membership_id=c.owner_membership_id,
        status=c.status,
        archived_at=c.archived_at,
        created_by_user_id=c.created_by_user_id,
        created_at=c.created_at,
        updated_at=c.updated_at,
        custom_fields=item.custom_fields,
    )


@router.post(
    "",
    response_model=ContactResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a tenant-scoped CRM contact",
)
def create_contact(
    payload: CreateContactRequest,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(get_authenticated_principal),
    tenant_ctx: TenantContext = Depends(require_permission(Permission.CRM_WRITE)),
    session: Session = Depends(get_db_session),
) -> ContactResponse:
    kwargs: dict = {}
    if "owner_membership_id" in payload.model_fields_set:
        kwargs["owner_membership_id"] = payload.owner_membership_id
    item = CrmService(session).create_contact(
        tenant_ctx,
        actor_user_id=principal.user.id,
        correlation_id=get_correlation_id(request),
        first_name=payload.first_name,
        last_name=payload.last_name,
        display_name=payload.display_name,
        email=payload.email,
        phone=payload.phone,
        alternate_phone=payload.alternate_phone,
        description=payload.description,
        custom_fields=payload.custom_fields,
        **kwargs,
    )
    return _to_contact_response(item)


@router.get(
    "",
    response_model=ContactListResponse,
    summary="List CRM contacts in the active organization",
)
def list_contacts(
    contact_status: str = Query(
        default="active", alias="status", pattern="^(active|archived|all)$"
    ),
    search: Optional[str] = Query(default=None, max_length=150),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    tenant_ctx: TenantContext = Depends(require_permission(Permission.CRM_READ)),
    session: Session = Depends(get_db_session),
) -> ContactListResponse:
    items, total = CrmService(session).list_contacts(
        tenant_ctx,
        status=contact_status,
        search=search,
        limit=limit,
        offset=offset,
    )
    return ContactListResponse(
        items=[_to_contact_response(i) for i in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/{contact_id}",
    response_model=ContactResponse,
    summary="Get a CRM contact by ID",
)
def get_contact(
    contact_id: str,
    tenant_ctx: TenantContext = Depends(require_permission(Permission.CRM_READ)),
    session: Session = Depends(get_db_session),
) -> ContactResponse:
    item = CrmService(session).get_contact(tenant_ctx, contact_id=contact_id)
    return _to_contact_response(item)


@router.patch(
    "/{contact_id}",
    response_model=ContactResponse,
    summary="Update a CRM contact",
)
def update_contact(
    contact_id: str,
    payload: UpdateContactRequest,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(get_authenticated_principal),
    tenant_ctx: TenantContext = Depends(require_permission(Permission.CRM_WRITE)),
    session: Session = Depends(get_db_session),
) -> ContactResponse:
    item = CrmService(session).update_contact(
        tenant_ctx,
        actor_user_id=principal.user.id,
        correlation_id=get_correlation_id(request),
        contact_id=contact_id,
        fields_set=set(payload.model_fields_set),
        first_name=payload.first_name,
        last_name=payload.last_name,
        display_name=payload.display_name,
        email=payload.email,
        phone=payload.phone,
        alternate_phone=payload.alternate_phone,
        description=payload.description,
        owner_membership_id=payload.owner_membership_id,
        custom_fields=payload.custom_fields,
    )
    return _to_contact_response(item)


@router.post(
    "/{contact_id}/archive",
    response_model=ContactResponse,
    summary="Archive a CRM contact without deleting relationship history",
)
def archive_contact(
    contact_id: str,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(get_authenticated_principal),
    tenant_ctx: TenantContext = Depends(require_permission(Permission.CRM_ARCHIVE)),
    session: Session = Depends(get_db_session),
) -> ContactResponse:
    item = CrmService(session).archive_contact(
        tenant_ctx,
        actor_user_id=principal.user.id,
        correlation_id=get_correlation_id(request),
        contact_id=contact_id,
    )
    return _to_contact_response(item)


@router.get(
    "/{contact_id}/accounts",
    response_model=list[AccountContactResponse],
    summary="List accounts associated with a contact",
)
def list_contact_accounts(
    contact_id: str,
    include_ended: bool = Query(default=False),
    tenant_ctx: TenantContext = Depends(require_permission(Permission.CRM_READ)),
    session: Session = Depends(get_db_session),
) -> list[AccountContactResponse]:
    rows = CrmService(session).list_contact_accounts(
        tenant_ctx, contact_id=contact_id, include_ended=include_ended
    )
    return [
        AccountContactResponse(
            id=rel.id,
            organization_id=rel.organization_id,
            account_id=rel.account_id,
            contact_id=rel.contact_id,
            job_title=rel.job_title,
            department=rel.department,
            relationship_type=rel.relationship_type,
            is_primary=rel.is_primary,
            start_date=rel.start_date,
            end_date=rel.end_date,
            status=rel.status,
            created_at=rel.created_at,
            updated_at=rel.updated_at,
            account_name=account.name,
        )
        for rel, account in rows
    ]
