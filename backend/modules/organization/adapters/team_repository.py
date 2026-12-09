"""Tenant-scoped SQLAlchemy repository for teams and team memberships."""

from __future__ import annotations

from typing import Optional

from sqlalchemy import and_, func, select
from sqlalchemy.orm import Session

from backend.modules.identity_access.adapters.models import UserModel
from backend.modules.organization.adapters.models import (
    OrganizationMembershipModel,
    TeamMembershipModel,
    TeamModel,
)
from backend.platform.context import TenantContext
from backend.platform.persistence.database import utc_now
from backend.platform.persistence.tenant_guard import TenantScopedRepository


class SqlAlchemyTeamRepository(TenantScopedRepository):
    """Repository enforcing strict tenant scoping on teams and team memberships."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def create_team(
        self,
        tenant_context: TenantContext,
        *,
        name: str,
        description: Optional[str],
    ) -> TeamModel:
        org_id = self.require_organization_id(tenant_context)
        team = TeamModel(
            organization_id=org_id,
            name=name,
            description=description,
            status="active",
        )
        self._session.add(team)
        return team

    def get_team_by_id(
        self, tenant_context: TenantContext, team_id: str
    ) -> Optional[TeamModel]:
        org_id = self.require_organization_id(tenant_context)
        stmt = select(TeamModel).where(
            TeamModel.organization_id == org_id,
            TeamModel.id == team_id,
        )
        return self._session.scalar(stmt)

    def get_team_by_name(
        self, tenant_context: TenantContext, name: str
    ) -> Optional[TeamModel]:
        org_id = self.require_organization_id(tenant_context)
        stmt = select(TeamModel).where(
            TeamModel.organization_id == org_id,
            func.lower(TeamModel.name) == name.strip().lower(),
        )
        return self._session.scalar(stmt)

    def list_teams(
        self,
        tenant_context: TenantContext,
        *,
        include_inactive: bool = False,
    ) -> list[TeamModel]:
        org_id = self.require_organization_id(tenant_context)
        conditions = [TeamModel.organization_id == org_id]
        if not include_inactive:
            conditions.append(TeamModel.status == "active")
        stmt = (
            select(TeamModel)
            .where(and_(*conditions))
            .order_by(TeamModel.name.asc())
        )
        return list(self._session.scalars(stmt).all())

    def get_active_team_membership(
        self,
        tenant_context: TenantContext,
        *,
        team_id: str,
        membership_id: str,
    ) -> Optional[TeamMembershipModel]:
        org_id = self.require_organization_id(tenant_context)
        stmt = select(TeamMembershipModel).where(
            TeamMembershipModel.organization_id == org_id,
            TeamMembershipModel.team_id == team_id,
            TeamMembershipModel.membership_id == membership_id,
            TeamMembershipModel.status == "active",
        )
        return self._session.scalar(stmt)

    def add_team_membership(
        self,
        tenant_context: TenantContext,
        *,
        team_id: str,
        membership_id: str,
    ) -> TeamMembershipModel:
        org_id = self.require_organization_id(tenant_context)
        now = utc_now()
        tm = TeamMembershipModel(
            organization_id=org_id,
            team_id=team_id,
            membership_id=membership_id,
            status="active",
            joined_at=now,
            removed_at=None,
        )
        self._session.add(tm)
        return tm

    def list_team_members(
        self,
        tenant_context: TenantContext,
        *,
        team_id: str,
        include_removed: bool = False,
    ) -> list[tuple[TeamMembershipModel, OrganizationMembershipModel, UserModel]]:
        org_id = self.require_organization_id(tenant_context)
        conditions = [
            TeamMembershipModel.organization_id == org_id,
            TeamMembershipModel.team_id == team_id,
        ]
        if not include_removed:
            conditions.append(TeamMembershipModel.status == "active")
        stmt = (
            select(TeamMembershipModel, OrganizationMembershipModel, UserModel)
            .join(
                OrganizationMembershipModel,
                and_(
                    OrganizationMembershipModel.organization_id
                    == TeamMembershipModel.organization_id,
                    OrganizationMembershipModel.id == TeamMembershipModel.membership_id,
                ),
            )
            .join(UserModel, UserModel.id == OrganizationMembershipModel.user_id)
            .where(and_(*conditions))
            .order_by(TeamMembershipModel.joined_at.asc())
        )
        return list(self._session.execute(stmt).all())

    def get_active_team_ids_for_membership(
        self,
        tenant_context: TenantContext,
        *,
        membership_id: str,
    ) -> set[str]:
        """Return active team IDs where the given org membership holds an active assignment."""
        org_id = self.require_organization_id(tenant_context)
        stmt = (
            select(TeamModel.id)
            .join(
                TeamMembershipModel,
                and_(
                    TeamMembershipModel.organization_id == TeamModel.organization_id,
                    TeamMembershipModel.team_id == TeamModel.id,
                ),
            )
            .where(
                TeamModel.organization_id == org_id,
                TeamModel.status == "active",
                TeamMembershipModel.membership_id == membership_id,
                TeamMembershipModel.status == "active",
            )
        )
        return set(self._session.scalars(stmt).all())

    def get_active_member_ids_in_teams(
        self,
        tenant_context: TenantContext,
        *,
        team_ids: set[str],
    ) -> set[str]:
        """Return active org membership IDs assigned to any of the provided active teams."""
        org_id = self.require_organization_id(tenant_context)
        if not team_ids:
            return set()
        stmt = (
            select(TeamMembershipModel.membership_id)
            .join(
                TeamModel,
                and_(
                    TeamModel.organization_id == TeamMembershipModel.organization_id,
                    TeamModel.id == TeamMembershipModel.team_id,
                ),
            )
            .join(
                OrganizationMembershipModel,
                and_(
                    OrganizationMembershipModel.organization_id
                    == TeamMembershipModel.organization_id,
                    OrganizationMembershipModel.id == TeamMembershipModel.membership_id,
                ),
            )
            .where(
                TeamMembershipModel.organization_id == org_id,
                TeamMembershipModel.team_id.in_(team_ids),
                TeamMembershipModel.status == "active",
                TeamModel.status == "active",
                OrganizationMembershipModel.status == "active",
            )
        )
        return set(self._session.scalars(stmt).all())
