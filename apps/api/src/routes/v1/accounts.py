"""Thin HTTP routes for tenant-scoped CRM Accounts and Account-Contact links."""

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
from src.request_validation.crm_schemas import (
    CreateAccountRequest,
    EndAccountContactRequest,
    LinkAccountContactRequest,
    UpdateAccountContactRequest,
    UpdateAccountRequest,
)
from src.response_mapping.crm_schemas import (
    AccountContactResponse,
    AccountListResponse,
    AccountResponse,
)

router = APIRouter(prefix="/accounts", tags=["CRM Accounts"])


def _to_account_response(item) -> AccountResponse:
    acc = item.account
    return AccountResponse(
        id=acc.id,
        organization_id=acc.organization_id,
        name=acc.name,
        account_type=acc.account_type,
        entity_type=acc.entity_type,
        industry=acc.industry,
        website=acc.website,
        email=acc.email,
        phone=acc.phone,
        description=acc.description,
        billing_address=acc.billing_address,
        shipping_address=acc.shipping_address,
        owner_membership_id=acc.owner_membership_id,
        status=acc.status,
        archived_at=acc.archived_at,
        created_by_user_id=acc.created_by_user_id,
        created_at=acc.created_at,
        updated_at=acc.updated_at,
        custom_fields=item.custom_fields,
    )


def _to_relationship_response(
    rel, *, contact=None, account=None
) -> AccountContactResponse:
    return AccountContactResponse(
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
        contact_display_name=contact.display_name if contact is not None else None,
        contact_email=contact.email if contact is not None else None,
        account_name=account.name if account is not None else None,
    )


@router.post(
    "",
    response_model=AccountResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a tenant-scoped CRM account",
)
def create_account(
    payload: CreateAccountRequest,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(get_authenticated_principal),
    tenant_ctx: TenantContext = Depends(require_permission(Permission.CRM_WRITE)),
    session: Session = Depends(get_db_session),
) -> AccountResponse:
    kwargs: dict = {}
    if "owner_membership_id" in payload.model_fields_set:
        kwargs["owner_membership_id"] = payload.owner_membership_id
    result = CrmService(session).create_account(
        tenant_ctx,
        actor_user_id=principal.user.id,
        correlation_id=get_correlation_id(request),
        name=payload.name,
        account_type=payload.account_type,
        entity_type=payload.entity_type,
        industry=payload.industry,
        website=payload.website,
        email=payload.email,
        phone=payload.phone,
        description=payload.description,
        billing_address=payload.billing_address,
        shipping_address=payload.shipping_address,
        custom_fields=payload.custom_fields,
        **kwargs,
    )
    return _to_account_response(result)


@router.get(
    "",
    response_model=AccountListResponse,
    summary="List CRM accounts in the active organization",
)
def list_accounts(
    account_status: str = Query(
        default="active", alias="status", pattern="^(active|archived|all)$"
    ),
    search: Optional[str] = Query(default=None, max_length=150),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    tenant_ctx: TenantContext = Depends(require_permission(Permission.CRM_READ)),
    session: Session = Depends(get_db_session),
) -> AccountListResponse:
    items, total = CrmService(session).list_accounts(
        tenant_ctx,
        status=account_status,
        search=search,
        limit=limit,
        offset=offset,
    )
    return AccountListResponse(
        items=[_to_account_response(i) for i in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/{account_id}",
    response_model=AccountResponse,
    summary="Get a CRM account by ID",
)
def get_account(
    account_id: str,
    tenant_ctx: TenantContext = Depends(require_permission(Permission.CRM_READ)),
    session: Session = Depends(get_db_session),
) -> AccountResponse:
    item = CrmService(session).get_account(tenant_ctx, account_id=account_id)
    return _to_account_response(item)


@router.patch(
    "/{account_id}",
    response_model=AccountResponse,
    summary="Update a CRM account",
)
def update_account(
    account_id: str,
    payload: UpdateAccountRequest,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(get_authenticated_principal),
    tenant_ctx: TenantContext = Depends(require_permission(Permission.CRM_WRITE)),
    session: Session = Depends(get_db_session),
) -> AccountResponse:
    item = CrmService(session).update_account(
        tenant_ctx,
        actor_user_id=principal.user.id,
        correlation_id=get_correlation_id(request),
        account_id=account_id,
        fields_set=set(payload.model_fields_set),
        name=payload.name,
        account_type=payload.account_type,
        entity_type=payload.entity_type,
        industry=payload.industry,
        website=payload.website,
        email=payload.email,
        phone=payload.phone,
        description=payload.description,
        billing_address=payload.billing_address,
        shipping_address=payload.shipping_address,
        owner_membership_id=payload.owner_membership_id,
        custom_fields=payload.custom_fields,
    )
    return _to_account_response(item)


@router.post(
    "/{account_id}/archive",
    response_model=AccountResponse,
    summary="Archive a CRM account without deleting relationship history",
)
def archive_account(
    account_id: str,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(get_authenticated_principal),
    tenant_ctx: TenantContext = Depends(require_permission(Permission.CRM_ARCHIVE)),
    session: Session = Depends(get_db_session),
) -> AccountResponse:
    item = CrmService(session).archive_account(
        tenant_ctx,
        actor_user_id=principal.user.id,
        correlation_id=get_correlation_id(request),
        account_id=account_id,
    )
    return _to_account_response(item)


@router.post(
    "/{account_id}/contacts",
    response_model=AccountContactResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Link an existing contact to an account",
)
def link_contact_to_account(
    account_id: str,
    payload: LinkAccountContactRequest,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(get_authenticated_principal),
    tenant_ctx: TenantContext = Depends(require_permission(Permission.CRM_WRITE)),
    session: Session = Depends(get_db_session),
) -> AccountContactResponse:
    rel, account, contact = CrmService(session).link_contact_to_account(
        tenant_ctx,
        actor_user_id=principal.user.id,
        correlation_id=get_correlation_id(request),
        account_id=account_id,
        contact_id=payload.contact_id,
        job_title=payload.job_title,
        department=payload.department,
        relationship_type=payload.relationship_type,
        is_primary=payload.is_primary,
        start_date=payload.start_date,
        end_date=payload.end_date,
    )
    return _to_relationship_response(rel, contact=contact, account=account)


@router.get(
    "/{account_id}/contacts",
    response_model=list[AccountContactResponse],
    summary="List contacts linked to an account",
)
def list_account_contacts(
    account_id: str,
    include_ended: bool = Query(default=False),
    tenant_ctx: TenantContext = Depends(require_permission(Permission.CRM_READ)),
    session: Session = Depends(get_db_session),
) -> list[AccountContactResponse]:
    rows = CrmService(session).list_account_contacts(
        tenant_ctx, account_id=account_id, include_ended=include_ended
    )
    return [_to_relationship_response(rel, contact=contact) for rel, contact in rows]


@router.patch(
    "/{account_id}/contacts/{relationship_id}",
    response_model=AccountContactResponse,
    summary="Update an active account-contact relationship",
)
def update_account_contact(
    account_id: str,
    relationship_id: str,
    payload: UpdateAccountContactRequest,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(get_authenticated_principal),
    tenant_ctx: TenantContext = Depends(require_permission(Permission.CRM_WRITE)),
    session: Session = Depends(get_db_session),
) -> AccountContactResponse:
    rel = CrmService(session).update_account_contact(
        tenant_ctx,
        actor_user_id=principal.user.id,
        correlation_id=get_correlation_id(request),
        account_id=account_id,
        relationship_id=relationship_id,
        fields_set=set(payload.model_fields_set),
        job_title=payload.job_title,
        department=payload.department,
        relationship_type=payload.relationship_type,
        is_primary=payload.is_primary,
        start_date=payload.start_date,
        end_date=payload.end_date,
    )
    return _to_relationship_response(rel)


@router.post(
    "/{account_id}/contacts/{relationship_id}/end",
    response_model=AccountContactResponse,
    summary="End an active account-contact relationship while retaining history",
)
def end_account_contact(
    account_id: str,
    relationship_id: str,
    request: Request,
    payload: Optional[EndAccountContactRequest] = None,
    principal: AuthenticatedPrincipal = Depends(get_authenticated_principal),
    tenant_ctx: TenantContext = Depends(require_permission(Permission.CRM_WRITE)),
    session: Session = Depends(get_db_session),
) -> AccountContactResponse:
    rel = CrmService(session).end_account_contact(
        tenant_ctx,
        actor_user_id=principal.user.id,
        correlation_id=get_correlation_id(request),
        account_id=account_id,
        relationship_id=relationship_id,
        end_date=payload.end_date if payload is not None else None,
    )
    return _to_relationship_response(rel)
