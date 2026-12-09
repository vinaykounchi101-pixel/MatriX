"""Application service for tenant-configurable CRM Pipelines and Stages."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Optional

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.modules.audit.adapters.audit_repository import SqlAlchemyAuditRepository
from backend.modules.crm.adapters.custom_field_repository import (
    SqlAlchemyCustomFieldRepository,
)
from backend.modules.crm.adapters.models import PipelineModel, PipelineStageModel
from backend.modules.crm.adapters.pipeline_repository import SqlAlchemyPipelineRepository
from backend.modules.crm.domain.validators import (
    normalize_stage_category,
    normalize_stage_required_fields,
)
from backend.modules.organization.adapters.repositories import (
    SqlAlchemyOrganizationRepository,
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

_DEFAULT_PIPELINE_NAME = "Standard Pipeline"
_DEFAULT_PIPELINE_STAGES: tuple[dict[str, Any], ...] = (
    {
        "name": "Qualification",
        "stage_category": "open",
        "required_fields": [],
        "requires_lost_reason": False,
    },
    {
        "name": "Proposal / Evaluation",
        "stage_category": "open",
        "required_fields": [],
        "requires_lost_reason": False,
    },
    {
        "name": "Won / Completed",
        "stage_category": "won",
        "required_fields": [],
        "requires_lost_reason": False,
    },
    {
        "name": "Lost / Closed",
        "stage_category": "lost",
        "required_fields": [],
        "requires_lost_reason": True,
    },
)


@dataclass(frozen=True)
class PipelineWithStages:
    pipeline: PipelineModel
    stages: list[PipelineStageModel]


class PipelineService:
    """Service coordinating tenant-scoped pipeline & stage configuration."""

    def __init__(self, session: Session) -> None:
        self._session = session
        self._pipelines = SqlAlchemyPipelineRepository(session)
        self._custom_fields = SqlAlchemyCustomFieldRepository(session)
        self._orgs = SqlAlchemyOrganizationRepository(session)
        self._audit = SqlAlchemyAuditRepository(session)

    @staticmethod
    def _require_permission(tenant_context: TenantContext, permission: Permission) -> None:
        if not tenant_context.has_permission(permission.value):
            raise PermissionDeniedError(
                f"Missing required permission '{permission.value}'.",
                details={"permission": permission.value},
            )

    def _validate_stage_required_fields(
        self,
        tenant_context: TenantContext,
        required_fields: Optional[list[str]],
    ) -> list[str]:
        normalized = normalize_stage_required_fields(required_fields)
        cf_reqs = [item for item in normalized if item.startswith("custom_fields.")]
        if cf_reqs:
            active_defs = self._custom_fields.list_definitions(
                tenant_context,
                entity_type="opportunity",
                include_archived=False,
            )
            active_keys = {d.field_key for d in active_defs}
            for item in cf_reqs:
                cf_key = item.split(".", 1)[1]
                if cf_key not in active_keys:
                    raise ValidationError(
                        f"Required stage custom field '{cf_key}' does not match an active opportunity custom field."
                    )
        return normalized

    def ensure_default_pipeline_in_transaction(
        self,
        tenant_context: TenantContext,
        *,
        actor_user_id: Optional[str] = None,
        correlation_id: str = "system-default-pipeline",
    ) -> PipelineWithStages:
        """Ensure the tenant has at least one active usable default pipeline."""
        existing = self._pipelines.get_default_pipeline(tenant_context)
        if existing is not None:
            stages = self._pipelines.list_stages(
                tenant_context, pipeline_id=existing.id, include_inactive=True
            )
            return PipelineWithStages(pipeline=existing, stages=stages)

        self._orgs.lock_organization_for_update(tenant_context)
        existing_after_lock = self._pipelines.get_default_pipeline(tenant_context)
        if existing_after_lock is not None:
            stages = self._pipelines.list_stages(
                tenant_context,
                pipeline_id=existing_after_lock.id,
                include_inactive=True,
            )
            return PipelineWithStages(pipeline=existing_after_lock, stages=stages)

        active_any = self._pipelines.list_pipelines(
            tenant_context, include_archived=False
        )
        if active_any:
            first_pipe = active_any[0]
            first_pipe.is_default = True
            first_pipe.updated_at = utc_now()
            self._session.flush()
            stages = self._pipelines.list_stages(
                tenant_context, pipeline_id=first_pipe.id, include_inactive=True
            )
            return PipelineWithStages(pipeline=first_pipe, stages=stages)

        pipeline = self._pipelines.create_pipeline(
            tenant_context,
            name=_DEFAULT_PIPELINE_NAME,
            description="General-purpose default CRM pipeline.",
            is_default=True,
            created_by_user_id=actor_user_id,
        )
        self._session.flush()

        created_stages: list[PipelineStageModel] = []
        for idx, spec in enumerate(_DEFAULT_PIPELINE_STAGES, start=1):
            stage = self._pipelines.create_stage(
                tenant_context,
                pipeline_id=pipeline.id,
                name=spec["name"],
                stage_category=spec["stage_category"],
                display_order=idx,
                required_fields_json=list(spec["required_fields"]),
                requires_lost_reason=bool(spec["requires_lost_reason"]),
            )
            created_stages.append(stage)
        self._session.flush()

        self._audit.record(
            event_type="crm.pipeline.created",
            outcome="success",
            correlation_id=correlation_id,
            organization_id=tenant_context.organization_id,
            actor_user_id=actor_user_id,
            target_type="pipeline",
            target_id=pipeline.id,
            metadata={"name": pipeline.name, "is_default": True, "auto_seeded": True},
        )
        return PipelineWithStages(pipeline=pipeline, stages=created_stages)

    def list_pipelines(
        self,
        tenant_context: TenantContext,
        *,
        include_archived: bool = False,
        actor_user_id: Optional[str] = None,
        correlation_id: str = "pipeline-list",
    ) -> list[PipelineWithStages]:
        self._require_permission(tenant_context, Permission.CRM_PIPELINES_READ)
        pipelines = self._pipelines.list_pipelines(
            tenant_context, include_archived=include_archived
        )
        if not any(p.status == "active" for p in pipelines):
            self.ensure_default_pipeline_in_transaction(
                tenant_context,
                actor_user_id=actor_user_id,
                correlation_id=correlation_id,
            )
            self._session.commit()
            pipelines = self._pipelines.list_pipelines(
                tenant_context, include_archived=include_archived
            )

        stages_by_pipeline = self._pipelines.list_stages_bulk(
            tenant_context, pipeline_ids=[p.id for p in pipelines]
        )
        return [
            PipelineWithStages(pipeline=p, stages=stages_by_pipeline.get(p.id, []))
            for p in pipelines
        ]

    def get_pipeline(
        self, tenant_context: TenantContext, *, pipeline_id: str
    ) -> PipelineWithStages:
        self._require_permission(tenant_context, Permission.CRM_PIPELINES_READ)
        pipeline = self._pipelines.get_pipeline_by_id(tenant_context, pipeline_id)
        if pipeline is None:
            raise ResourceNotFoundError("Pipeline not found.")
        stages = self._pipelines.list_stages(
            tenant_context, pipeline_id=pipeline.id, include_inactive=True
        )
        return PipelineWithStages(pipeline=pipeline, stages=stages)

    def create_pipeline(
        self,
        tenant_context: TenantContext,
        *,
        actor_user_id: str,
        correlation_id: str,
        name: str,
        description: Optional[str] = None,
        is_default: bool = False,
        stages: Optional[list[dict[str, Any]]] = None,
    ) -> PipelineWithStages:
        self._require_permission(tenant_context, Permission.CRM_PIPELINES_MANAGE)
        cleaned_name = name.strip()
        if not cleaned_name or len(cleaned_name) > 120:
            raise ValidationError("Pipeline name must be between 1 and 120 characters.")

        stage_specs = stages if stages is not None else [dict(s) for s in _DEFAULT_PIPELINE_STAGES]
        if not stage_specs:
            raise ValidationError("Pipeline must define at least one stage.")

        validated_stages: list[dict[str, Any]] = []
        seen_stage_names: set[str] = set()
        for raw_stage in stage_specs:
            s_name = str(raw_stage.get("name", "")).strip()
            if not s_name or len(s_name) > 120:
                raise ValidationError("Stage name must be between 1 and 120 characters.")
            if s_name.lower() in seen_stage_names:
                raise ValidationError(
                    f"Duplicate stage name '{s_name}' within pipeline definition."
                )
            seen_stage_names.add(s_name.lower())
            s_cat = normalize_stage_category(str(raw_stage.get("stage_category", "open")))
            s_reqs = self._validate_stage_required_fields(
                tenant_context, raw_stage.get("required_fields")
            )
            validated_stages.append(
                {
                    "name": s_name,
                    "stage_category": s_cat,
                    "required_fields": s_reqs,
                    "requires_lost_reason": bool(raw_stage.get("requires_lost_reason", False)),
                }
            )

        self._orgs.lock_organization_for_update(tenant_context)
        if self._pipelines.get_active_pipeline_by_name(tenant_context, cleaned_name) is not None:
            raise ConflictError(f"An active pipeline named '{cleaned_name}' already exists.")

        existing_default = self._pipelines.get_default_pipeline(tenant_context)
        effective_default = is_default or (existing_default is None)
        if effective_default and existing_default is not None:
            existing_default.is_default = False
            existing_default.updated_at = utc_now()
            self._session.flush()

        pipeline = self._pipelines.create_pipeline(
            tenant_context,
            name=cleaned_name,
            description=description.strip() if description and description.strip() else None,
            is_default=effective_default,
            created_by_user_id=actor_user_id,
        )
        try:
            self._session.flush()
        except IntegrityError as exc:
            self._session.rollback()
            raise ConflictError(f"An active pipeline named '{cleaned_name}' already exists.") from exc

        created_stages: list[PipelineStageModel] = []
        for idx, spec in enumerate(validated_stages, start=1):
            stage = self._pipelines.create_stage(
                tenant_context,
                pipeline_id=pipeline.id,
                name=spec["name"],
                stage_category=spec["stage_category"],
                display_order=idx,
                required_fields_json=spec["required_fields"],
                requires_lost_reason=spec["requires_lost_reason"],
            )
            created_stages.append(stage)
        self._session.flush()

        self._audit.record(
            event_type="crm.pipeline.created",
            outcome="success",
            correlation_id=correlation_id,
            organization_id=tenant_context.organization_id,
            actor_user_id=actor_user_id,
            target_type="pipeline",
            target_id=pipeline.id,
            metadata={
                "name": pipeline.name,
                "is_default": pipeline.is_default,
                "stage_count": len(created_stages),
            },
        )
        self._session.commit()
        self._session.refresh(pipeline)
        return PipelineWithStages(pipeline=pipeline, stages=created_stages)

    def update_pipeline(
        self,
        tenant_context: TenantContext,
        *,
        actor_user_id: str,
        correlation_id: str,
        pipeline_id: str,
        fields_set: set[str],
        name: Optional[str] = None,
        description: Optional[str] = None,
        is_default: Optional[bool] = None,
    ) -> PipelineWithStages:
        self._require_permission(tenant_context, Permission.CRM_PIPELINES_MANAGE)
        self._orgs.lock_organization_for_update(tenant_context)
        pipeline = self._pipelines.get_pipeline_by_id(tenant_context, pipeline_id)
        if pipeline is None:
            raise ResourceNotFoundError("Pipeline not found.")
        if pipeline.status != "active":
            raise ConflictError("Archived pipelines cannot be modified.")

        prev_name = pipeline.name
        prev_default = pipeline.is_default

        if "name" in fields_set:
            if not name or not name.strip() or len(name.strip()) > 120:
                raise ValidationError("Pipeline name must be between 1 and 120 characters.")
            cleaned_name = name.strip()
            existing = self._pipelines.get_active_pipeline_by_name(tenant_context, cleaned_name)
            if existing is not None and existing.id != pipeline.id:
                raise ConflictError(f"An active pipeline named '{cleaned_name}' already exists.")
            pipeline.name = cleaned_name

        if "description" in fields_set:
            pipeline.description = (
                description.strip() if description and description.strip() else None
            )

        if "is_default" in fields_set and is_default is not None:
            if not is_default and pipeline.is_default:
                raise ConflictError(
                    "Assign another pipeline as default instead of clearing the active default pipeline."
                )
            if is_default and not pipeline.is_default:
                old_default = self._pipelines.get_default_pipeline(tenant_context)
                if old_default is not None and old_default.id != pipeline.id:
                    old_default.is_default = False
                    old_default.updated_at = utc_now()
                    self._session.flush()
                pipeline.is_default = True

        pipeline.updated_at = utc_now()
        try:
            self._session.flush()
        except IntegrityError as exc:
            self._session.rollback()
            raise ConflictError("Pipeline update conflicts with existing pipeline settings.") from exc

        self._audit.record(
            event_type="crm.pipeline.updated",
            outcome="success",
            correlation_id=correlation_id,
            organization_id=tenant_context.organization_id,
            actor_user_id=actor_user_id,
            target_type="pipeline",
            target_id=pipeline.id,
            metadata={
                "updated_fields": sorted(fields_set),
                "previous_name": prev_name,
                "new_name": pipeline.name,
                "previous_is_default": prev_default,
                "new_is_default": pipeline.is_default,
            },
        )
        self._session.commit()
        self._session.refresh(pipeline)
        stages = self._pipelines.list_stages(
            tenant_context, pipeline_id=pipeline.id, include_inactive=True
        )
        return PipelineWithStages(pipeline=pipeline, stages=stages)

    def archive_pipeline(
        self,
        tenant_context: TenantContext,
        *,
        actor_user_id: str,
        correlation_id: str,
        pipeline_id: str,
    ) -> PipelineWithStages:
        self._require_permission(tenant_context, Permission.CRM_PIPELINES_MANAGE)
        self._orgs.lock_organization_for_update(tenant_context)
        pipeline = self._pipelines.get_pipeline_by_id(tenant_context, pipeline_id)
        if pipeline is None:
            raise ResourceNotFoundError("Pipeline not found.")

        if pipeline.status != "archived":
            if pipeline.is_default:
                raise ConflictError(
                    "Cannot archive the active default pipeline; assign another default pipeline first."
                )
            active_opp_count = self._pipelines.count_active_opportunities_in_pipeline(
                tenant_context, pipeline.id
            )
            if active_opp_count > 0:
                raise ConflictError(
                    "Cannot archive a pipeline that still contains active opportunities."
                )
            now = utc_now()
            pipeline.status = "archived"
            pipeline.archived_at = now
            pipeline.updated_at = now
            self._audit.record(
                event_type="crm.pipeline.archived",
                outcome="success",
                correlation_id=correlation_id,
                organization_id=tenant_context.organization_id,
                actor_user_id=actor_user_id,
                target_type="pipeline",
                target_id=pipeline.id,
                metadata={"name": pipeline.name},
            )
            self._session.commit()
            self._session.refresh(pipeline)

        stages = self._pipelines.list_stages(
            tenant_context, pipeline_id=pipeline.id, include_inactive=True
        )
        return PipelineWithStages(pipeline=pipeline, stages=stages)

    def create_stage(
        self,
        tenant_context: TenantContext,
        *,
        actor_user_id: str,
        correlation_id: str,
        pipeline_id: str,
        name: str,
        stage_category: str = "open",
        display_order: Optional[int] = None,
        required_fields: Optional[list[str]] = None,
        requires_lost_reason: bool = False,
    ) -> PipelineStageModel:
        self._require_permission(tenant_context, Permission.CRM_PIPELINES_MANAGE)
        cleaned_name = name.strip()
        if not cleaned_name or len(cleaned_name) > 120:
            raise ValidationError("Stage name must be between 1 and 120 characters.")
        normalized_cat = normalize_stage_category(stage_category)
        normalized_reqs = self._validate_stage_required_fields(
            tenant_context, required_fields
        )

        self._orgs.lock_organization_for_update(tenant_context)
        pipeline = self._pipelines.get_pipeline_by_id(tenant_context, pipeline_id)
        if pipeline is None:
            raise ResourceNotFoundError("Pipeline not found.")
        if pipeline.status != "active":
            raise ConflictError("Cannot add stages to an archived pipeline.")

        if (
            self._pipelines.get_active_stage_by_name(
                tenant_context, pipeline_id=pipeline.id, name=cleaned_name
            )
            is not None
        ):
            raise ConflictError(
                f"An active stage named '{cleaned_name}' already exists in this pipeline."
            )

        existing_stages = self._pipelines.list_stages(
            tenant_context, pipeline_id=pipeline.id, include_inactive=True
        )
        target_order = (
            display_order
            if display_order is not None
            else (max((s.display_order for s in existing_stages), default=0) + 1)
        )
        if target_order < 1:
            raise ValidationError("display_order must be a positive integer.")

        stage = self._pipelines.create_stage(
            tenant_context,
            pipeline_id=pipeline.id,
            name=cleaned_name,
            stage_category=normalized_cat,
            display_order=target_order,
            required_fields_json=normalized_reqs,
            requires_lost_reason=requires_lost_reason,
        )
        try:
            self._session.flush()
        except IntegrityError as exc:
            self._session.rollback()
            raise ConflictError(
                f"An active stage named '{cleaned_name}' already exists in this pipeline."
            ) from exc

        self._audit.record(
            event_type="crm.stage.created",
            outcome="success",
            correlation_id=correlation_id,
            organization_id=tenant_context.organization_id,
            actor_user_id=actor_user_id,
            target_type="pipeline_stage",
            target_id=stage.id,
            metadata={
                "pipeline_id": pipeline.id,
                "name": stage.name,
                "stage_category": stage.stage_category,
                "display_order": stage.display_order,
            },
        )
        self._session.commit()
        self._session.refresh(stage)
        return stage

    def update_stage(
        self,
        tenant_context: TenantContext,
        *,
        actor_user_id: str,
        correlation_id: str,
        pipeline_id: str,
        stage_id: str,
        fields_set: set[str],
        name: Optional[str] = None,
        stage_category: Optional[str] = None,
        required_fields: Optional[list[str]] = None,
        requires_lost_reason: Optional[bool] = None,
    ) -> PipelineStageModel:
        self._require_permission(tenant_context, Permission.CRM_PIPELINES_MANAGE)
        self._orgs.lock_organization_for_update(tenant_context)
        pipeline = self._pipelines.get_pipeline_by_id(tenant_context, pipeline_id)
        if pipeline is None:
            raise ResourceNotFoundError("Pipeline not found.")
        if pipeline.status != "active":
            raise ConflictError("Stages of an archived pipeline cannot be modified.")

        stage = self._pipelines.get_stage_by_id(
            tenant_context, pipeline_id=pipeline.id, stage_id=stage_id
        )
        if stage is None:
            raise ResourceNotFoundError("Pipeline stage not found.")

        prev_name = stage.name
        if "name" in fields_set:
            if not name or not name.strip() or len(name.strip()) > 120:
                raise ValidationError("Stage name must be between 1 and 120 characters.")
            cleaned_name = name.strip()
            existing = self._pipelines.get_active_stage_by_name(
                tenant_context, pipeline_id=pipeline.id, name=cleaned_name
            )
            if existing is not None and existing.id != stage.id and stage.is_active:
                raise ConflictError(
                    f"An active stage named '{cleaned_name}' already exists in this pipeline."
                )
            stage.name = cleaned_name

        if "stage_category" in fields_set:
            if not stage_category:
                raise ValidationError("stage_category cannot be null or empty.")
            stage.stage_category = normalize_stage_category(stage_category)

        if "required_fields" in fields_set:
            stage.required_fields_json = self._validate_stage_required_fields(
                tenant_context, required_fields
            )

        if "requires_lost_reason" in fields_set and requires_lost_reason is not None:
            stage.requires_lost_reason = bool(requires_lost_reason)

        stage.updated_at = utc_now()
        try:
            self._session.flush()
        except IntegrityError as exc:
            self._session.rollback()
            raise ConflictError("Stage update conflicts with existing stage names.") from exc

        self._audit.record(
            event_type="crm.stage.updated",
            outcome="success",
            correlation_id=correlation_id,
            organization_id=tenant_context.organization_id,
            actor_user_id=actor_user_id,
            target_type="pipeline_stage",
            target_id=stage.id,
            metadata={
                "pipeline_id": pipeline.id,
                "updated_fields": sorted(fields_set),
                "previous_name": prev_name,
                "new_name": stage.name,
            },
        )
        self._session.commit()
        self._session.refresh(stage)
        return stage

    def reorder_stages(
        self,
        tenant_context: TenantContext,
        *,
        actor_user_id: str,
        correlation_id: str,
        pipeline_id: str,
        stage_ids: list[str],
    ) -> list[PipelineStageModel]:
        self._require_permission(tenant_context, Permission.CRM_PIPELINES_MANAGE)
        self._orgs.lock_organization_for_update(tenant_context)
        pipeline = self._pipelines.get_pipeline_by_id(tenant_context, pipeline_id)
        if pipeline is None:
            raise ResourceNotFoundError("Pipeline not found.")
        if pipeline.status != "active":
            raise ConflictError("Cannot reorder stages of an archived pipeline.")

        active_stages = self._pipelines.list_stages(
            tenant_context, pipeline_id=pipeline.id, include_inactive=False
        )
        active_by_id = {s.id: s for s in active_stages}
        if len(stage_ids) != len(active_stages) or set(stage_ids) != set(active_by_id):
            raise ValidationError(
                "stage_ids must contain an exact, duplicate-free ordering of all active stages in the pipeline."
            )

        now = utc_now()
        for idx, sid in enumerate(stage_ids, start=1):
            st = active_by_id[sid]
            st.display_order = idx
            st.updated_at = now
        self._session.flush()

        self._audit.record(
            event_type="crm.stage.reordered",
            outcome="success",
            correlation_id=correlation_id,
            organization_id=tenant_context.organization_id,
            actor_user_id=actor_user_id,
            target_type="pipeline",
            target_id=pipeline.id,
            metadata={"ordered_stage_ids": list(stage_ids)},
        )
        self._session.commit()
        return self._pipelines.list_stages(
            tenant_context, pipeline_id=pipeline.id, include_inactive=True
        )

    def deactivate_stage(
        self,
        tenant_context: TenantContext,
        *,
        actor_user_id: str,
        correlation_id: str,
        pipeline_id: str,
        stage_id: str,
    ) -> PipelineStageModel:
        self._require_permission(tenant_context, Permission.CRM_PIPELINES_MANAGE)
        self._orgs.lock_organization_for_update(tenant_context)
        pipeline = self._pipelines.get_pipeline_by_id(tenant_context, pipeline_id)
        if pipeline is None:
            raise ResourceNotFoundError("Pipeline not found.")
        stage = self._pipelines.get_stage_by_id(
            tenant_context, pipeline_id=pipeline.id, stage_id=stage_id
        )
        if stage is None:
            raise ResourceNotFoundError("Pipeline stage not found.")

        if stage.is_active:
            active_stages = self._pipelines.list_stages(
                tenant_context, pipeline_id=pipeline.id, include_inactive=False
            )
            if len(active_stages) <= 1:
                raise ConflictError(
                    "Cannot deactivate the last active stage in a pipeline."
                )
            opp_count = self._pipelines.count_active_opportunities_in_stage(
                tenant_context, stage.id
            )
            if opp_count > 0:
                raise ConflictError(
                    "Cannot deactivate a stage that still contains active opportunities."
                )
            now = utc_now()
            stage.is_active = False
            stage.deactivated_at = now
            stage.updated_at = now
            self._audit.record(
                event_type="crm.stage.deactivated",
                outcome="success",
                correlation_id=correlation_id,
                organization_id=tenant_context.organization_id,
                actor_user_id=actor_user_id,
                target_type="pipeline_stage",
                target_id=stage.id,
                metadata={"pipeline_id": pipeline.id, "name": stage.name},
            )
            self._session.commit()
            self._session.refresh(stage)
        return stage

    def reactivate_stage(
        self,
        tenant_context: TenantContext,
        *,
        actor_user_id: str,
        correlation_id: str,
        pipeline_id: str,
        stage_id: str,
    ) -> PipelineStageModel:
        self._require_permission(tenant_context, Permission.CRM_PIPELINES_MANAGE)
        self._orgs.lock_organization_for_update(tenant_context)
        pipeline = self._pipelines.get_pipeline_by_id(tenant_context, pipeline_id)
        if pipeline is None:
            raise ResourceNotFoundError("Pipeline not found.")
        if pipeline.status != "active":
            raise ConflictError("Cannot reactivate stages inside an archived pipeline.")
        stage = self._pipelines.get_stage_by_id(
            tenant_context, pipeline_id=pipeline.id, stage_id=stage_id
        )
        if stage is None:
            raise ResourceNotFoundError("Pipeline stage not found.")

        if not stage.is_active:
            existing_same_name = self._pipelines.get_active_stage_by_name(
                tenant_context, pipeline_id=pipeline.id, name=stage.name
            )
            if existing_same_name is not None and existing_same_name.id != stage.id:
                raise ConflictError(
                    f"Another active stage named '{stage.name}' already exists in this pipeline."
                )
            stage.is_active = True
            stage.deactivated_at = None
            stage.updated_at = utc_now()
            self._audit.record(
                event_type="crm.stage.reactivated",
                outcome="success",
                correlation_id=correlation_id,
                organization_id=tenant_context.organization_id,
                actor_user_id=actor_user_id,
                target_type="pipeline_stage",
                target_id=stage.id,
                metadata={"pipeline_id": pipeline.id, "name": stage.name},
            )
            self._session.commit()
            self._session.refresh(stage)
        return stage
