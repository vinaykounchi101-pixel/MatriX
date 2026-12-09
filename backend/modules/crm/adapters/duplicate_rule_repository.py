"""Tenant-scoped SQLAlchemy repository for CRM duplicate-prevention rule settings."""

from __future__ import annotations

from typing import Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.modules.crm.adapters.models import CrmDuplicateRuleModel
from backend.platform.context import TenantContext
from backend.platform.persistence.database import utc_now
from backend.platform.persistence.tenant_guard import TenantScopedRepository


class SqlAlchemyDuplicateRuleRepository(TenantScopedRepository):
    """Repository enforcing strict tenant scoping on duplicate rule configurations."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def list_rules(self, tenant_context: TenantContext) -> list[CrmDuplicateRuleModel]:
        org_id = self.require_organization_id(tenant_context)
        stmt = select(CrmDuplicateRuleModel).where(
            CrmDuplicateRuleModel.organization_id == org_id
        )
        return list(self._session.scalars(stmt).all())

    def get_rule(
        self,
        tenant_context: TenantContext,
        *,
        entity_type: str,
        match_field: str,
    ) -> Optional[CrmDuplicateRuleModel]:
        org_id = self.require_organization_id(tenant_context)
        stmt = select(CrmDuplicateRuleModel).where(
            CrmDuplicateRuleModel.organization_id == org_id,
            CrmDuplicateRuleModel.entity_type == entity_type,
            CrmDuplicateRuleModel.match_field == match_field,
        )
        return self._session.scalar(stmt)

    def upsert_rule(
        self,
        tenant_context: TenantContext,
        *,
        entity_type: str,
        match_field: str,
        is_enabled: bool,
    ) -> CrmDuplicateRuleModel:
        org_id = self.require_organization_id(tenant_context)
        existing = self.get_rule(
            tenant_context, entity_type=entity_type, match_field=match_field
        )
        if existing is None:
            existing = CrmDuplicateRuleModel(
                organization_id=org_id,
                entity_type=entity_type,
                match_field=match_field,
                is_enabled=is_enabled,
            )
            self._session.add(existing)
            return existing

        existing.is_enabled = is_enabled
        existing.updated_at = utc_now()
        return existing
