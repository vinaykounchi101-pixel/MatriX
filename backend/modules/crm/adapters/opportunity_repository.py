"""Tenant-scoped SQLAlchemy repository for CRM Opportunities."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Optional

from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session

from backend.modules.crm.adapters.models import OpportunityModel
from backend.platform.context import TenantContext
from backend.platform.persistence.tenant_guard import TenantScopedRepository


class SqlAlchemyOpportunityRepository(TenantScopedRepository):
    """Repository enforcing fail-closed tenant isolation on Opportunities."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def create_opportunity(
        self,
        tenant_context: TenantContext,
        *,
        title: str,
        description: Optional[str],
        pipeline_id: str,
        stage_id: str,
        amount: Optional[Decimal],
        currency_code: Optional[str],
        expected_close_date: Optional[date],
        lost_reason: Optional[str],
        closed_at: Optional[datetime],
        owner_membership_id: Optional[str],
        assigned_team_id: Optional[str],
        account_id: Optional[str],
        contact_id: Optional[str],
        lead_id: Optional[str],
        created_by_user_id: Optional[str],
    ) -> OpportunityModel:
        org_id = self.require_organization_id(tenant_context)
        opportunity = OpportunityModel(
            organization_id=org_id,
            title=title,
            description=description,
            pipeline_id=pipeline_id,
            stage_id=stage_id,
            amount=amount,
            currency_code=currency_code,
            expected_close_date=expected_close_date,
            lost_reason=lost_reason,
            closed_at=closed_at,
            owner_membership_id=owner_membership_id,
            assigned_team_id=assigned_team_id,
            account_id=account_id,
            contact_id=contact_id,
            lead_id=lead_id,
            status="active",
            created_by_user_id=created_by_user_id,
        )
        self._session.add(opportunity)
        return opportunity

    def get_opportunity_by_id(
        self, tenant_context: TenantContext, opportunity_id: str
    ) -> Optional[OpportunityModel]:
        org_id = self.require_organization_id(tenant_context)
        stmt = select(OpportunityModel).where(
            OpportunityModel.organization_id == org_id,
            OpportunityModel.id == opportunity_id,
        )
        return self._session.scalar(stmt)

    def list_opportunities(
        self,
        tenant_context: TenantContext,
        *,
        status: Optional[str] = "active",
        pipeline_id: Optional[str] = None,
        stage_id: Optional[str] = None,
        owner_membership_id: Optional[str] = None,
        assigned_team_id: Optional[str] = None,
        account_id: Optional[str] = None,
        contact_id: Optional[str] = None,
        lead_id: Optional[str] = None,
        unrestricted_scope: bool = True,
        team_scope_only: bool = False,
        actor_membership_id: Optional[str] = None,
        visible_owner_membership_ids: Optional[set[str]] = None,
        visible_team_ids: Optional[set[str]] = None,
        search: Optional[str] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[OpportunityModel], int]:
        org_id = self.require_organization_id(tenant_context)
        conditions = [OpportunityModel.organization_id == org_id]

        if not unrestricted_scope:
            owner_ids = visible_owner_membership_ids or set()
            team_ids = visible_team_ids or set()
            scope_clauses = []
            if team_scope_only:
                if owner_ids:
                    scope_clauses.append(
                        and_(
                            OpportunityModel.assigned_team_id.is_(None),
                            OpportunityModel.owner_membership_id.in_(owner_ids),
                        )
                    )
                if team_ids:
                    scope_clauses.append(
                        OpportunityModel.assigned_team_id.in_(team_ids)
                    )
            else:
                if actor_membership_id:
                    scope_clauses.append(
                        OpportunityModel.owner_membership_id == actor_membership_id
                    )
                if team_ids:
                    scope_clauses.append(
                        and_(
                            OpportunityModel.assigned_team_id.in_(team_ids),
                            OpportunityModel.owner_membership_id.is_(None),
                        )
                    )
            if not scope_clauses:
                return [], 0
            conditions.append(or_(*scope_clauses))

        if status and status != "all":
            conditions.append(OpportunityModel.status == status)
        if pipeline_id:
            conditions.append(OpportunityModel.pipeline_id == pipeline_id)
        if stage_id:
            conditions.append(OpportunityModel.stage_id == stage_id)
        if owner_membership_id:
            conditions.append(OpportunityModel.owner_membership_id == owner_membership_id)
        if assigned_team_id:
            conditions.append(OpportunityModel.assigned_team_id == assigned_team_id)
        if account_id:
            conditions.append(OpportunityModel.account_id == account_id)
        if contact_id:
            conditions.append(OpportunityModel.contact_id == contact_id)
        if lead_id:
            conditions.append(OpportunityModel.lead_id == lead_id)
        if search:
            pattern = f"%{search.strip().lower()}%"
            conditions.append(
                or_(
                    func.lower(OpportunityModel.title).like(pattern),
                    func.lower(func.coalesce(OpportunityModel.description, "")).like(
                        pattern
                    ),
                )
            )

        count_stmt = (
            select(func.count())
            .select_from(OpportunityModel)
            .where(and_(*conditions))
        )
        total = int(self._session.scalar(count_stmt) or 0)

        stmt = (
            select(OpportunityModel)
            .where(and_(*conditions))
            .order_by(OpportunityModel.created_at.desc(), OpportunityModel.title.asc())
            .limit(limit)
            .offset(offset)
        )
        items = list(self._session.scalars(stmt).all())
        return items, total
