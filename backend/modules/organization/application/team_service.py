"""Application service for tenant-scoped teams and team memberships."""

from __future__ import annotations

from typing import Optional

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.modules.audit.adapters.audit_repository import SqlAlchemyAuditRepository
from backend.modules.identity_access.adapters.models import UserModel
from backend.modules.organization.adapters.models import (
    OrganizationMembershipModel,
    TeamMembershipModel,
    TeamModel,
)
from backend.modules.organization.adapters.repositories import (
    SqlAlchemyOrganizationRepository,
)
from backend.modules.organization.adapters.team_repository import (
    SqlAlchemyTeamRepository,
)
from backend.platform.authorization import Permission
from backend.platform.context import TenantContext
from backend.platform.errors import (
    ConflictError,
    PermissionDeniedError,
    ResourceNotFoundError,
    ValidationError,
)
from backend.platform.persistence.database import utc_now

_ALLOWED_TEAM_STATUSES = frozenset({"active", "inactive"})


class TeamService:
    """Service coordinating tenant-scoped teams and flat multi-team memberships."""

    def __init__(self, session: Session) -> None:
        self._session = session
        self._teams = SqlAlchemyTeamRepository(session)
        self._orgs = SqlAlchemyOrganizationRepository(session)
        self._audit = SqlAlchemyAuditRepository(session)

    @staticmethod
    def _require_permission(tenant_context: TenantContext, permission: Permission) -> None:
        if not tenant_context.has_permission(permission.value):
            raise PermissionDeniedError(
                f"Missing required permission '{permission.value}'.",
                details={"permission": permission.value},
            )

    def create_team(
        self,
        tenant_context: TenantContext,
        *,
        actor_user_id: str,
        correlation_id: str,
        name: str,
        description: Optional[str] = None,
    ) -> TeamModel:
        self._require_permission(tenant_context, Permission.TEAM_MANAGE)
        cleaned_name = name.strip()
        if not cleaned_name or len(cleaned_name) > 120:
            raise ValidationError("Team name must be between 1 and 120 characters.")

        if self._teams.get_team_by_name(tenant_context, cleaned_name) is not None:
            raise ConflictError(f"A team named '{cleaned_name}' already exists.")

        cleaned_desc = description.strip() if description is not None else None
        team = self._teams.create_team(
            tenant_context,
            name=cleaned_name,
            description=cleaned_desc or None,
        )
        try:
            self._session.flush()
        except IntegrityError as exc:
            self._session.rollback()
            raise ConflictError(f"A team named '{cleaned_name}' already exists.") from exc

        self._audit.record(
            event_type="team.created",
            outcome="success",
            correlation_id=correlation_id,
            organization_id=tenant_context.organization_id,
            actor_user_id=actor_user_id,
            target_type="team",
            target_id=team.id,
            metadata={"name": team.name},
        )
        self._session.commit()
        self._session.refresh(team)
        return team

    def list_teams(
        self,
        tenant_context: TenantContext,
        *,
        include_inactive: bool = False,
    ) -> list[TeamModel]:
        self._require_permission(tenant_context, Permission.TEAM_READ)
        return self._teams.list_teams(
            tenant_context, include_inactive=include_inactive
        )

    def get_team(
        self,
        tenant_context: TenantContext,
        *,
        team_id: str,
    ) -> TeamModel:
        self._require_permission(tenant_context, Permission.TEAM_READ)
        team = self._teams.get_team_by_id(tenant_context, team_id)
        if team is None:
            raise ResourceNotFoundError("Team not found.")
        return team

    def update_team(
        self,
        tenant_context: TenantContext,
        *,
        actor_user_id: str,
        correlation_id: str,
        team_id: str,
        name: Optional[str] = None,
        description: Optional[str] = None,
        status: Optional[str] = None,
    ) -> TeamModel:
        self._require_permission(tenant_context, Permission.TEAM_MANAGE)
        team = self._teams.get_team_by_id(tenant_context, team_id)
        if team is None:
            raise ResourceNotFoundError("Team not found.")

        if name is not None:
            cleaned_name = name.strip()
            if not cleaned_name or len(cleaned_name) > 120:
                raise ValidationError("Team name must be between 1 and 120 characters.")
            existing = self._teams.get_team_by_name(tenant_context, cleaned_name)
            if existing is not None and existing.id != team.id:
                raise ConflictError(f"A team named '{cleaned_name}' already exists.")
            team.name = cleaned_name

        if description is not None:
            team.description = description.strip() or None

        if status is not None:
            normalized_status = status.strip().lower()
            if normalized_status not in _ALLOWED_TEAM_STATUSES:
                raise ValidationError(
                    "Team status must be one of: active, inactive."
                )
            team.status = normalized_status

        team.updated_at = utc_now()
        try:
            self._session.flush()
        except IntegrityError as exc:
            self._session.rollback()
            raise ConflictError("Team update conflicts with existing team state.") from exc

        self._audit.record(
            event_type="team.updated",
            outcome="success",
            correlation_id=correlation_id,
            organization_id=tenant_context.organization_id,
            actor_user_id=actor_user_id,
            target_type="team",
            target_id=team.id,
            metadata={"name": team.name, "status": team.status},
        )
        self._session.commit()
        self._session.refresh(team)
        return team

    def list_team_members(
        self,
        tenant_context: TenantContext,
        *,
        team_id: str,
        include_removed: bool = False,
    ) -> list[tuple[TeamMembershipModel, OrganizationMembershipModel, UserModel]]:
        self._require_permission(tenant_context, Permission.TEAM_READ)
        team = self._teams.get_team_by_id(tenant_context, team_id)
        if team is None:
            raise ResourceNotFoundError("Team not found.")
        return self._teams.list_team_members(
            tenant_context, team_id=team_id, include_removed=include_removed
        )

    def add_member(
        self,
        tenant_context: TenantContext,
        *,
        actor_user_id: str,
        correlation_id: str,
        team_id: str,
        membership_id: str,
    ) -> tuple[TeamMembershipModel, OrganizationMembershipModel, UserModel]:
        self._require_permission(tenant_context, Permission.TEAM_MANAGE)
        team = self._teams.get_team_by_id(tenant_context, team_id)
        if team is None:
            raise ResourceNotFoundError("Team not found.")
        if team.status != "active":
            raise ConflictError("Cannot assign members to an inactive team.")

        org_member_row = self._orgs.get_scoped_membership_by_id(
            tenant_context, membership_id
        )
        if org_member_row is None:
            raise ValidationError(
                "Assigned membership does not belong to this organization."
            )
        org_membership, user = org_member_row
        if org_membership.status != "active" or not user.is_active:
            raise ValidationError(
                "Assigned membership must be active within this organization."
            )

        existing = self._teams.get_active_team_membership(
            tenant_context, team_id=team_id, membership_id=membership_id
        )
        if existing is not None:
            raise ConflictError("Member is already actively assigned to this team.")

        team_membership = self._teams.add_team_membership(
            tenant_context, team_id=team.id, membership_id=org_membership.id
        )
        try:
            self._session.flush()
        except IntegrityError as exc:
            self._session.rollback()
            raise ConflictError("Member is already actively assigned to this team.") from exc

        self._audit.record(
            event_type="team.member.added",
            outcome="success",
            correlation_id=correlation_id,
            organization_id=tenant_context.organization_id,
            actor_user_id=actor_user_id,
            target_type="team_membership",
            target_id=team_membership.id,
            metadata={
                "team_id": team.id,
                "membership_id": org_membership.id,
                "user_id": user.id,
            },
        )
        self._session.commit()
        self._session.refresh(team_membership)
        return team_membership, org_membership, user

    def remove_member(
        self,
        tenant_context: TenantContext,
        *,
        actor_user_id: str,
        correlation_id: str,
        team_id: str,
        membership_id: str,
    ) -> TeamMembershipModel:
        self._require_permission(tenant_context, Permission.TEAM_MANAGE)
        team = self._teams.get_team_by_id(tenant_context, team_id)
        if team is None:
            raise ResourceNotFoundError("Team not found.")

        active = self._teams.get_active_team_membership(
            tenant_context, team_id=team_id, membership_id=membership_id
        )
        if active is None:
            raise ResourceNotFoundError("Active team membership not found.")

        now = utc_now()
        active.status = "removed"
        active.removed_at = now
        active.updated_at = now

        self._audit.record(
            event_type="team.member.removed",
            outcome="success",
            correlation_id=correlation_id,
            organization_id=tenant_context.organization_id,
            actor_user_id=actor_user_id,
            target_type="team_membership",
            target_id=active.id,
            metadata={
                "team_id": team.id,
                "membership_id": membership_id,
            },
        )
        self._session.commit()
        self._session.refresh(active)
        return active
