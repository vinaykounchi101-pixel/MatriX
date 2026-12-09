"""Tenant-scoped SQLAlchemy repositories for organizations and memberships."""

from typing import Optional

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from backend.modules.identity_access.adapters.models import UserModel
from backend.modules.organization.adapters.models import (
    OrganizationMembershipModel,
    OrganizationModel,
)
from backend.platform.authorization import RoleCode
from backend.platform.context import TenantContext
from backend.platform.persistence import TenantScopedRepository


class SqlAlchemyOrganizationRepository(TenantScopedRepository):
    """Data-access layer for tenant organizations and memberships."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def get_by_slug(self, slug: str) -> Optional[OrganizationModel]:
        stmt = select(OrganizationModel).where(OrganizationModel.slug == slug)
        return self._session.scalar(stmt)

    def get_active_membership_for_user(
        self, *, organization_id: str, user_id: str
    ) -> Optional[tuple[OrganizationModel, OrganizationMembershipModel]]:
        """Verify active membership and active organization for context resolution."""
        stmt = (
            select(OrganizationModel, OrganizationMembershipModel)
            .join(
                OrganizationMembershipModel,
                OrganizationMembershipModel.organization_id == OrganizationModel.id,
            )
            .where(
                OrganizationModel.id == organization_id,
                OrganizationModel.status == "active",
                OrganizationMembershipModel.user_id == user_id,
                OrganizationMembershipModel.status == "active",
            )
        )
        row = self._session.execute(stmt).first()
        if row is None:
            return None
        return row[0], row[1]

    def list_active_for_user(
        self, user_id: str
    ) -> list[tuple[OrganizationModel, OrganizationMembershipModel]]:
        stmt = (
            select(OrganizationModel, OrganizationMembershipModel)
            .join(
                OrganizationMembershipModel,
                OrganizationMembershipModel.organization_id == OrganizationModel.id,
            )
            .where(
                OrganizationMembershipModel.user_id == user_id,
                OrganizationMembershipModel.status == "active",
                OrganizationModel.status == "active",
            )
            .order_by(OrganizationModel.created_at.asc())
        )
        return [(row[0], row[1]) for row in self._session.execute(stmt).all()]

    def create_with_owner(
        self,
        *,
        name: str,
        slug: str,
        industry_key: str,
        owner_user_id: str,
    ) -> tuple[OrganizationModel, OrganizationMembershipModel]:
        org = OrganizationModel(
            name=name.strip(),
            slug=slug,
            industry_key=industry_key.strip().lower(),
            status="active",
            owner_user_id=owner_user_id,
        )
        self._session.add(org)
        self._session.flush()

        membership = OrganizationMembershipModel(
            organization_id=org.id,
            user_id=owner_user_id,
            role_code=RoleCode.OWNER.value,
            status="active",
        )
        self._session.add(membership)
        self._session.flush()
        return org, membership

    def get_scoped_organization(
        self, tenant_ctx: TenantContext
    ) -> Optional[OrganizationModel]:
        org_id = self.require_organization_id(tenant_ctx)
        stmt = select(OrganizationModel).where(OrganizationModel.id == org_id)
        return self._session.scalar(stmt)

    def update_scoped_organization(
        self,
        tenant_ctx: TenantContext,
        *,
        name: Optional[str] = None,
        industry_key: Optional[str] = None,
    ) -> Optional[OrganizationModel]:
        org = self.get_scoped_organization(tenant_ctx)
        if org is None:
            return None
        if name is not None:
            org.name = name.strip()
        if industry_key is not None:
            org.industry_key = industry_key.strip().lower()
        self._session.flush()
        return org

    def list_scoped_members(
        self, tenant_ctx: TenantContext
    ) -> list[tuple[OrganizationMembershipModel, UserModel]]:
        org_id = self.require_organization_id(tenant_ctx)
        stmt = (
            select(OrganizationMembershipModel, UserModel)
            .join(UserModel, UserModel.id == OrganizationMembershipModel.user_id)
            .where(OrganizationMembershipModel.organization_id == org_id)
            .order_by(OrganizationMembershipModel.created_at.asc())
        )
        return [(row[0], row[1]) for row in self._session.execute(stmt).all()]

    def get_scoped_membership_by_user(
        self, tenant_ctx: TenantContext, user_id: str
    ) -> Optional[OrganizationMembershipModel]:
        org_id = self.require_organization_id(tenant_ctx)
        stmt = select(OrganizationMembershipModel).where(
            OrganizationMembershipModel.organization_id == org_id,
            OrganizationMembershipModel.user_id == user_id,
        )
        return self._session.scalar(stmt)

    def get_scoped_membership_by_id(
        self, tenant_ctx: TenantContext, membership_id: str
    ) -> Optional[tuple[OrganizationMembershipModel, UserModel]]:
        org_id = self.require_organization_id(tenant_ctx)
        stmt = (
            select(OrganizationMembershipModel, UserModel)
            .join(UserModel, UserModel.id == OrganizationMembershipModel.user_id)
            .where(
                OrganizationMembershipModel.organization_id == org_id,
                OrganizationMembershipModel.id == membership_id,
            )
        )
        row = self._session.execute(stmt).first()
        if row is None:
            return None
        return row[0], row[1]

    def add_scoped_membership(
        self,
        tenant_ctx: TenantContext,
        *,
        user_id: str,
        role_code: str,
    ) -> OrganizationMembershipModel:
        org_id = self.require_organization_id(tenant_ctx)
        membership = OrganizationMembershipModel(
            organization_id=org_id,
            user_id=user_id,
            role_code=role_code,
            status="active",
        )
        self._session.add(membership)
        self._session.flush()
        return membership

    def count_active_owners(self, tenant_ctx: TenantContext) -> int:
        org_id = self.require_organization_id(tenant_ctx)
        stmt = (
            select(func.count())
            .select_from(OrganizationMembershipModel)
            .where(
                OrganizationMembershipModel.organization_id == org_id,
                OrganizationMembershipModel.role_code == RoleCode.OWNER.value,
                OrganizationMembershipModel.status == "active",
            )
        )
        return int(self._session.scalar(stmt) or 0)

    def lock_organization_for_update(self, tenant_ctx: TenantContext) -> None:
        """Acquire a row-level lock on PostgreSQL to serialize owner/role transitions."""
        org_id = self.require_organization_id(tenant_ctx)
        stmt = select(OrganizationModel).where(OrganizationModel.id == org_id)
        bind = self._session.get_bind()
        if bind is not None and bind.dialect.name != "sqlite":
            stmt = stmt.with_for_update()
        self._session.scalar(stmt)

    def get_active_owner_excluding(
        self, tenant_ctx: TenantContext, *, excluded_membership_id: str
    ) -> Optional[OrganizationMembershipModel]:
        org_id = self.require_organization_id(tenant_ctx)
        stmt = (
            select(OrganizationMembershipModel)
            .where(
                OrganizationMembershipModel.organization_id == org_id,
                OrganizationMembershipModel.role_code == RoleCode.OWNER.value,
                OrganizationMembershipModel.status == "active",
                OrganizationMembershipModel.id != excluded_membership_id,
            )
            .order_by(OrganizationMembershipModel.created_at.asc())
        )
        return self._session.scalar(stmt)

    def count_organizations(self) -> int:
        stmt = select(func.count()).select_from(OrganizationModel)
        return int(self._session.scalar(stmt) or 0)
