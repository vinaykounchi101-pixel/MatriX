"""Application service for multi-tenant organizations, memberships, and RBAC."""

from dataclasses import dataclass
import re
from typing import Optional

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.modules.audit.adapters.audit_repository import SqlAlchemyAuditRepository
from backend.modules.identity_access.adapters.models import UserModel
from backend.modules.identity_access.adapters.repositories import (
    SqlAlchemyRefreshTokenRepository,
    SqlAlchemyUserRepository,
)
from backend.modules.identity_access.domain.tokens import (
    JwtAccessTokenService,
    hash_refresh_token,
)
from backend.modules.organization.adapters.models import (
    OrganizationMembershipModel,
    OrganizationModel,
)
from backend.modules.organization.adapters.repositories import (
    SqlAlchemyOrganizationRepository,
)
from backend.platform.authorization import (
    Permission,
    RoleCode,
    can_assign_role,
    can_modify_member,
    permissions_for_role,
)
from backend.platform.context import TenantContext
from backend.platform.errors.exceptions import (
    ConflictError,
    PermissionDeniedError,
    ResourceNotFoundError,
    ValidationError,
)

_SLUG_CLEAN_RE = re.compile(r"[^a-z0-9]+")
_ALLOWED_MEMBER_STATUSES = {"active", "suspended", "deactivated"}


def _slugify(name: str) -> str:
    slug = _SLUG_CLEAN_RE.sub("-", name.strip().lower()).strip("-")
    return slug or "organization"


@dataclass(frozen=True, slots=True)
class OrganizationMembershipView:
    membership: OrganizationMembershipModel
    user: UserModel


@dataclass(frozen=True, slots=True)
class SwitchOrganizationResult:
    organization: OrganizationModel
    membership: OrganizationMembershipModel
    access_token: str
    permissions: frozenset[str]


class OrganizationService:
    """Enforces organization lifecycle, active-tenant switching, RBAC, and isolation."""

    def __init__(
        self,
        session: Session,
        *,
        token_service: Optional[JwtAccessTokenService] = None,
    ) -> None:
        self._session = session
        self._orgs = SqlAlchemyOrganizationRepository(session)
        self._users = SqlAlchemyUserRepository(session)
        self._refresh_tokens = SqlAlchemyRefreshTokenRepository(session)
        self._audit = SqlAlchemyAuditRepository(session)
        self._token_service = token_service

    def create_organization(
        self,
        *,
        owner_user: UserModel,
        name: str,
        slug: Optional[str],
        industry_key: str,
        correlation_id: str,
    ) -> tuple[OrganizationModel, OrganizationMembershipModel]:
        resolved_slug = _slugify(slug if slug else name)
        if self._orgs.get_by_slug(resolved_slug) is not None:
            raise ConflictError(
                f"Organization slug '{resolved_slug}' is already taken."
            )

        try:
            org, membership = self._orgs.create_with_owner(
                name=name,
                slug=resolved_slug,
                industry_key=industry_key,
                owner_user_id=owner_user.id,
            )
            self._audit.record(
                event_type="organization.created",
                outcome="success",
                organization_id=org.id,
                actor_user_id=owner_user.id,
                target_type="organization",
                target_id=org.id,
                correlation_id=correlation_id,
                metadata={"industry_key": org.industry_key},
            )
            self._session.commit()
            return org, membership
        except IntegrityError as exc:
            self._session.rollback()
            raise ConflictError(
                f"Organization slug '{resolved_slug}' is already taken."
            ) from exc

    def list_for_user(
        self, *, user_id: str
    ) -> list[tuple[OrganizationModel, OrganizationMembershipModel]]:
        return self._orgs.list_active_for_user(user_id)

    def switch_organization(
        self,
        *,
        user: UserModel,
        target_organization_id: str,
        session_id: str,
        raw_refresh_token: Optional[str],
        correlation_id: str,
    ) -> SwitchOrganizationResult:
        if self._token_service is None:
            raise RuntimeError("Token service is required for organization switch.")

        match = self._orgs.get_active_membership_for_user(
            organization_id=target_organization_id,
            user_id=user.id,
        )
        if match is None:
            self._audit.record(
                event_type="tenant.switch.denied",
                outcome="denied",
                actor_user_id=user.id,
                target_type="organization",
                target_id=target_organization_id,
                correlation_id=correlation_id,
            )
            self._session.commit()
            raise PermissionDeniedError(
                "You do not have active membership in the requested organization.",
                code="ORGANIZATION_ACCESS_DENIED",
            )

        org, membership = match
        if raw_refresh_token:
            token_record = self._refresh_tokens.get_by_hash(
                hash_refresh_token(raw_refresh_token)
            )
            if (
                token_record is not None
                and token_record.user_id == user.id
                and token_record.revoked_at is None
            ):
                self._refresh_tokens.update_active_organization(
                    token_record, organization_id=org.id
                )

        access_token = self._token_service.issue_token(
            user_id=user.id,
            session_id=session_id,
            active_organization_id=org.id,
            is_platform_super_admin=user.is_platform_super_admin,
        )
        self._audit.record(
            event_type="tenant.switch",
            outcome="success",
            organization_id=org.id,
            actor_user_id=user.id,
            target_type="organization",
            target_id=org.id,
            correlation_id=correlation_id,
        )
        self._session.commit()
        return SwitchOrganizationResult(
            organization=org,
            membership=membership,
            access_token=access_token,
            permissions=permissions_for_role(membership.role_code),
        )

    def get_organization(self, *, tenant_ctx: TenantContext) -> OrganizationModel:
        if not tenant_ctx.has_permission(Permission.ORG_READ):
            raise PermissionDeniedError("Permission 'org.read' is required.")
        org = self._orgs.get_scoped_organization(tenant_ctx)
        if org is None:
            raise ResourceNotFoundError("Organization not found.")
        return org

    def update_organization(
        self,
        *,
        tenant_ctx: TenantContext,
        actor_user_id: str,
        name: Optional[str],
        industry_key: Optional[str],
        correlation_id: str,
    ) -> OrganizationModel:
        if not tenant_ctx.has_permission(Permission.ORG_UPDATE):
            raise PermissionDeniedError("Permission 'org.update' is required.")
        org = self._orgs.update_scoped_organization(
            tenant_ctx, name=name, industry_key=industry_key
        )
        if org is None:
            raise ResourceNotFoundError("Organization not found.")
        self._audit.record(
            event_type="organization.updated",
            outcome="success",
            organization_id=org.id,
            actor_user_id=actor_user_id,
            target_type="organization",
            target_id=org.id,
            correlation_id=correlation_id,
        )
        self._session.commit()
        return org

    def list_members(
        self, *, tenant_ctx: TenantContext
    ) -> list[OrganizationMembershipView]:
        if not tenant_ctx.has_permission(Permission.ORG_MEMBERS_READ):
            raise PermissionDeniedError("Permission 'org.members.read' is required.")
        rows = self._orgs.list_scoped_members(tenant_ctx)
        return [
            OrganizationMembershipView(membership=m, user=u) for m, u in rows
        ]

    def add_member(
        self,
        *,
        tenant_ctx: TenantContext,
        actor_user_id: str,
        email: str,
        role_code: str,
        correlation_id: str,
    ) -> OrganizationMembershipView:
        if not tenant_ctx.has_permission(Permission.ORG_MEMBERS_MANAGE):
            raise PermissionDeniedError("Permission 'org.members.manage' is required.")

        try:
            validated_role = RoleCode(role_code).value
        except ValueError as exc:
            raise ValidationError(f"Unsupported role '{role_code}'.") from exc

        actor_role = tenant_ctx.role_code or ""
        if not can_assign_role(actor_role, validated_role):
            self._audit.record(
                event_type="organization.member.escalation_denied",
                outcome="denied",
                organization_id=tenant_ctx.organization_id,
                actor_user_id=actor_user_id,
                correlation_id=correlation_id,
                metadata={"requested_role": validated_role},
            )
            self._session.commit()
            raise PermissionDeniedError(
                "You cannot assign a role higher than your own grant."
            )

        target_user = self._users.get_by_email(email)
        if target_user is None:
            raise ResourceNotFoundError(
                "No registered MatriX user found for the specified email."
            )

        existing = self._orgs.get_scoped_membership_by_user(tenant_ctx, target_user.id)
        if existing is not None:
            raise ConflictError("User is already a member of this organization.")

        try:
            membership = self._orgs.add_scoped_membership(
                tenant_ctx, user_id=target_user.id, role_code=validated_role
            )
            self._audit.record(
                event_type="organization.member.added",
                outcome="success",
                organization_id=tenant_ctx.organization_id,
                actor_user_id=actor_user_id,
                target_type="organization_membership",
                target_id=membership.id,
                correlation_id=correlation_id,
                metadata={"target_user_id": target_user.id, "role_code": validated_role},
            )
            self._session.commit()
            return OrganizationMembershipView(membership=membership, user=target_user)
        except IntegrityError as exc:
            self._session.rollback()
            raise ConflictError(
                "User is already a member of this organization."
            ) from exc

    def update_member(
        self,
        *,
        tenant_ctx: TenantContext,
        actor_user_id: str,
        membership_id: str,
        role_code: Optional[str],
        status: Optional[str],
        correlation_id: str,
    ) -> OrganizationMembershipView:
        if not tenant_ctx.has_permission(Permission.ORG_MEMBERS_MANAGE):
            raise PermissionDeniedError("Permission 'org.members.manage' is required.")

        row = self._orgs.get_scoped_membership_by_id(tenant_ctx, membership_id)
        if row is None:
            raise ResourceNotFoundError("Organization membership not found.")
        membership, target_user = row

        new_role: Optional[str] = None
        if role_code is not None:
            try:
                new_role = RoleCode(role_code).value
            except ValueError as exc:
                raise ValidationError(f"Unsupported role '{role_code}'.") from exc

        if status is not None and status not in _ALLOWED_MEMBER_STATUSES:
            raise ValidationError(f"Unsupported membership status '{status}'.")

        actor_role = tenant_ctx.role_code or ""
        if not can_modify_member(actor_role, membership.role_code, new_role):
            self._audit.record(
                event_type="organization.member.escalation_denied",
                outcome="denied",
                organization_id=tenant_ctx.organization_id,
                actor_user_id=actor_user_id,
                target_type="organization_membership",
                target_id=membership.id,
                correlation_id=correlation_id,
                metadata={
                    "current_role": membership.role_code,
                    "requested_role": new_role,
                },
            )
            self._session.commit()
            raise PermissionDeniedError(
                "You do not have permission to modify this membership or grant that role."
            )

        self._orgs.lock_organization_for_update(tenant_ctx)

        was_active_owner = (
            membership.role_code == RoleCode.OWNER.value
            and membership.status == "active"
        )
        effective_role = new_role if new_role is not None else membership.role_code
        effective_status = status if status is not None else membership.status
        remains_active_owner = (
            effective_role == RoleCode.OWNER.value and effective_status == "active"
        )
        if was_active_owner and not remains_active_owner:
            if self._orgs.count_active_owners(tenant_ctx) <= 1:
                raise ConflictError(
                    "Cannot demote or deactivate the last active organization owner."
                )
            org = self._orgs.get_scoped_organization(tenant_ctx)
            if org is not None and org.owner_user_id == membership.user_id:
                successor = self._orgs.get_active_owner_excluding(
                    tenant_ctx, excluded_membership_id=membership.id
                )
                if successor is not None:
                    org.owner_user_id = successor.user_id

        membership.role_code = effective_role
        membership.status = effective_status
        self._session.flush()

        self._audit.record(
            event_type="organization.member.updated",
            outcome="success",
            organization_id=tenant_ctx.organization_id,
            actor_user_id=actor_user_id,
            target_type="organization_membership",
            target_id=membership.id,
            correlation_id=correlation_id,
            metadata={"role_code": membership.role_code, "status": membership.status},
        )
        self._session.commit()
        return OrganizationMembershipView(membership=membership, user=target_user)
