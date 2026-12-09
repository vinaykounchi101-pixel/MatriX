"""Tenant-scoped SQLAlchemy repository for configurable CRM Pipelines and Stages."""

from __future__ import annotations

from typing import Optional

from sqlalchemy import and_, func, select
from sqlalchemy.orm import Session

from backend.modules.crm.adapters.models import (
    OpportunityModel,
    PipelineModel,
    PipelineStageModel,
)
from backend.platform.context import TenantContext
from backend.platform.persistence.tenant_guard import TenantScopedRepository


class SqlAlchemyPipelineRepository(TenantScopedRepository):
    """Repository enforcing fail-closed tenant isolation on Pipelines and Stages."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def create_pipeline(
        self,
        tenant_context: TenantContext,
        *,
        name: str,
        description: Optional[str],
        is_default: bool,
        created_by_user_id: Optional[str],
    ) -> PipelineModel:
        org_id = self.require_organization_id(tenant_context)
        pipeline = PipelineModel(
            organization_id=org_id,
            name=name,
            description=description,
            is_default=is_default,
            status="active",
            created_by_user_id=created_by_user_id,
        )
        self._session.add(pipeline)
        return pipeline

    def get_pipeline_by_id(
        self, tenant_context: TenantContext, pipeline_id: str
    ) -> Optional[PipelineModel]:
        org_id = self.require_organization_id(tenant_context)
        stmt = select(PipelineModel).where(
            PipelineModel.organization_id == org_id,
            PipelineModel.id == pipeline_id,
        )
        return self._session.scalar(stmt)

    def get_active_pipeline_by_name(
        self, tenant_context: TenantContext, name: str
    ) -> Optional[PipelineModel]:
        org_id = self.require_organization_id(tenant_context)
        stmt = select(PipelineModel).where(
            PipelineModel.organization_id == org_id,
            PipelineModel.status == "active",
            func.lower(PipelineModel.name) == name.strip().lower(),
        )
        return self._session.scalar(stmt)

    def get_default_pipeline(
        self, tenant_context: TenantContext
    ) -> Optional[PipelineModel]:
        org_id = self.require_organization_id(tenant_context)
        stmt = select(PipelineModel).where(
            PipelineModel.organization_id == org_id,
            PipelineModel.status == "active",
            PipelineModel.is_default.is_(True),
        )
        return self._session.scalar(stmt)

    def list_pipelines(
        self,
        tenant_context: TenantContext,
        *,
        include_archived: bool = False,
    ) -> list[PipelineModel]:
        org_id = self.require_organization_id(tenant_context)
        conditions = [PipelineModel.organization_id == org_id]
        if not include_archived:
            conditions.append(PipelineModel.status == "active")
        stmt = (
            select(PipelineModel)
            .where(and_(*conditions))
            .order_by(PipelineModel.is_default.desc(), PipelineModel.created_at.asc())
        )
        return list(self._session.scalars(stmt).all())

    def create_stage(
        self,
        tenant_context: TenantContext,
        *,
        pipeline_id: str,
        name: str,
        stage_category: str,
        display_order: int,
        required_fields_json: list[str],
        requires_lost_reason: bool,
    ) -> PipelineStageModel:
        org_id = self.require_organization_id(tenant_context)
        stage = PipelineStageModel(
            organization_id=org_id,
            pipeline_id=pipeline_id,
            name=name,
            stage_category=stage_category,
            display_order=display_order,
            required_fields_json=required_fields_json,
            requires_lost_reason=requires_lost_reason,
            is_active=True,
        )
        self._session.add(stage)
        return stage

    def get_stage_by_id(
        self,
        tenant_context: TenantContext,
        *,
        pipeline_id: str,
        stage_id: str,
    ) -> Optional[PipelineStageModel]:
        org_id = self.require_organization_id(tenant_context)
        stmt = select(PipelineStageModel).where(
            PipelineStageModel.organization_id == org_id,
            PipelineStageModel.pipeline_id == pipeline_id,
            PipelineStageModel.id == stage_id,
        )
        return self._session.scalar(stmt)

    def get_active_stage_by_name(
        self,
        tenant_context: TenantContext,
        *,
        pipeline_id: str,
        name: str,
    ) -> Optional[PipelineStageModel]:
        org_id = self.require_organization_id(tenant_context)
        stmt = select(PipelineStageModel).where(
            PipelineStageModel.organization_id == org_id,
            PipelineStageModel.pipeline_id == pipeline_id,
            PipelineStageModel.is_active.is_(True),
            func.lower(PipelineStageModel.name) == name.strip().lower(),
        )
        return self._session.scalar(stmt)

    def list_stages(
        self,
        tenant_context: TenantContext,
        *,
        pipeline_id: str,
        include_inactive: bool = True,
    ) -> list[PipelineStageModel]:
        org_id = self.require_organization_id(tenant_context)
        conditions = [
            PipelineStageModel.organization_id == org_id,
            PipelineStageModel.pipeline_id == pipeline_id,
        ]
        if not include_inactive:
            conditions.append(PipelineStageModel.is_active.is_(True))
        stmt = (
            select(PipelineStageModel)
            .where(and_(*conditions))
            .order_by(PipelineStageModel.display_order.asc(), PipelineStageModel.created_at.asc())
        )
        return list(self._session.scalars(stmt).all())

    def list_stages_bulk(
        self,
        tenant_context: TenantContext,
        *,
        pipeline_ids: list[str],
    ) -> dict[str, list[PipelineStageModel]]:
        org_id = self.require_organization_id(tenant_context)
        result: dict[str, list[PipelineStageModel]] = {pid: [] for pid in pipeline_ids}
        if not pipeline_ids:
            return result
        stmt = (
            select(PipelineStageModel)
            .where(
                PipelineStageModel.organization_id == org_id,
                PipelineStageModel.pipeline_id.in_(pipeline_ids),
            )
            .order_by(PipelineStageModel.display_order.asc(), PipelineStageModel.created_at.asc())
        )
        for stage in self._session.scalars(stmt).all():
            result.setdefault(stage.pipeline_id, []).append(stage)
        return result

    def count_active_opportunities_in_pipeline(
        self, tenant_context: TenantContext, pipeline_id: str
    ) -> int:
        org_id = self.require_organization_id(tenant_context)
        stmt = (
            select(func.count())
            .select_from(OpportunityModel)
            .where(
                OpportunityModel.organization_id == org_id,
                OpportunityModel.pipeline_id == pipeline_id,
                OpportunityModel.status == "active",
            )
        )
        return int(self._session.scalar(stmt) or 0)

    def count_active_opportunities_in_stage(
        self, tenant_context: TenantContext, stage_id: str
    ) -> int:
        org_id = self.require_organization_id(tenant_context)
        stmt = (
            select(func.count())
            .select_from(OpportunityModel)
            .where(
                OpportunityModel.organization_id == org_id,
                OpportunityModel.stage_id == stage_id,
                OpportunityModel.status == "active",
            )
        )
        return int(self._session.scalar(stmt) or 0)
