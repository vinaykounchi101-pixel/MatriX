"""Application service for tenant-scoped Opportunities, stage transitions, and custom fields."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Any, Optional

from sqlalchemy.orm import Session

from backend.modules.audit.adapters.audit_repository import SqlAlchemyAuditRepository
from backend.modules.audit.adapters.models import AuditEventModel
from backend.modules.crm.adapters.crm_repository import SqlAlchemyCrmRepository
from backend.modules.crm.adapters.models import (
    OpportunityModel,
    PipelineModel,
    PipelineStageModel,
)
from backend.modules.crm.adapters.opportunity_repository import (
    SqlAlchemyOpportunityRepository,
)
from backend.modules.crm.adapters.pipeline_repository import SqlAlchemyPipelineRepository
from backend.modules.crm.application.custom_field_service import CustomFieldService
from backend.modules.crm.application.lead_service import LeadService
from backend.modules.crm.application.pipeline_service import PipelineService
from backend.modules.crm.domain.validators import (
    normalize_currency_code,
    normalize_optional_amount,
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

_UNSET = object()


@dataclass(frozen=True)
class OpportunityWithDetails:
    opportunity: OpportunityModel
    pipeline_name: Optional[str]
    stage_name: Optional[str]
    stage_category: Optional[str]
    custom_fields: dict[str, Any]


@dataclass(frozen=True)
class _OpportunityVisibilityScope:
    unrestricted: bool
    team_scope: bool
    actor_membership_id: Optional[str]
    visible_team_ids: set[str]
    visible_owner_ids: set[str]


class OpportunityService:
    """Coordinates Opportunity CRUD, stage transitions, relationships, scope, and custom fields."""

    def __init__(self, session: Session) -> None:
        self._session = session
        self._opps = SqlAlchemyOpportunityRepository(session)
        self._pipelines = SqlAlchemyPipelineRepository(session)
        self._pipeline_svc = PipelineService(session)
        self._crm = SqlAlchemyCrmRepository(session)
        self._orgs = SqlAlchemyOrganizationRepository(session)
        self._teams = SqlAlchemyTeamRepository(session)
        self._custom_fields = CustomFieldService(session)
        self._lead_svc = LeadService(session)
        self._audit = SqlAlchemyAuditRepository(session)

    @staticmethod
    def _require_permission(tenant_context: TenantContext, permission: Permission) -> None:
        if not tenant_context.has_permission(permission.value):
            raise PermissionDeniedError(
                f"Missing required permission '{permission.value}'.",
                details={"permission": permission.value},
            )

    def _resolve_visibility_scope(
        self, tenant_context: TenantContext
    ) -> _OpportunityVisibilityScope:
        if tenant_context.has_permission(Permission.CRM_SCOPE_ORG.value):
            return _OpportunityVisibilityScope(
                unrestricted=True,
                team_scope=True,
                actor_membership_id=tenant_context.membership_id,
                visible_team_ids=set(),
                visible_owner_ids=set(),
            )

        membership_id = tenant_context.membership_id
        actor_teams: set[str] = set()
        if membership_id:
            actor_teams = self._teams.get_active_team_ids_for_membership(
                tenant_context, membership_id=membership_id
            )

        if tenant_context.has_permission(Permission.CRM_SCOPE_TEAM.value):
            if not actor_teams and not tenant_context.has_permission(Permission.CRM_WRITE.value):
                return _OpportunityVisibilityScope(
                    unrestricted=False,
                    team_scope=True,
                    actor_membership_id=None,
                    visible_team_ids=set(),
                    visible_owner_ids=set(),
                )
            visible_owners = self._teams.get_active_member_ids_in_teams(
                tenant_context, team_ids=actor_teams
            )
            if membership_id and (
                actor_teams or tenant_context.has_permission(Permission.CRM_WRITE.value)
            ):
                visible_owners.add(membership_id)
            return _OpportunityVisibilityScope(
                unrestricted=False,
                team_scope=True,
                actor_membership_id=membership_id,
                visible_team_ids=actor_teams,
                visible_owner_ids=visible_owners,
            )

        return _OpportunityVisibilityScope(
            unrestricted=False,
            team_scope=False,
            actor_membership_id=membership_id,
            visible_team_ids=actor_teams,
            visible_owner_ids={membership_id} if membership_id else set(),
        )

    @staticmethod
    def _is_opportunity_visible(
        scope: _OpportunityVisibilityScope, opp: OpportunityModel
    ) -> bool:
        if scope.unrestricted:
            return True
        if scope.team_scope:
            if (
                opp.assigned_team_id is not None
                and opp.assigned_team_id in scope.visible_team_ids
            ):
                return True
            if (
                opp.assigned_team_id is None
                and opp.owner_membership_id is not None
                and opp.owner_membership_id in scope.visible_owner_ids
            ):
                return True
            return False

        if (
            scope.actor_membership_id is not None
            and opp.owner_membership_id == scope.actor_membership_id
        ):
            return True
        if (
            opp.owner_membership_id is None
            and opp.assigned_team_id is not None
            and opp.assigned_team_id in scope.visible_team_ids
        ):
            return True
        return False

    def _require_visible_opportunity(
        self,
        tenant_context: TenantContext,
        *,
        actor_user_id: str,
        correlation_id: str,
        opportunity_id: str,
        action: str,
    ) -> tuple[OpportunityModel, _OpportunityVisibilityScope]:
        opp = self._opps.get_opportunity_by_id(tenant_context, opportunity_id)
        if opp is None:
            raise ResourceNotFoundError("Opportunity not found.")

        scope = self._resolve_visibility_scope(tenant_context)
        if not self._is_opportunity_visible(scope, opp):
            self._audit.record(
                event_type="crm.opportunity.access.denied",
                outcome="denied",
                correlation_id=correlation_id,
                organization_id=tenant_context.organization_id,
                actor_user_id=actor_user_id,
                target_type="opportunity",
                target_id=opp.id,
                metadata={"action": action},
            )
            self._session.commit()
            raise PermissionDeniedError(
                "You do not have permission to access this opportunity outside your assigned scope."
            )
        return opp, scope

    def _validate_owner_membership(
        self,
        tenant_context: TenantContext,
        *,
        scope: _OpportunityVisibilityScope,
        owner_membership_id: Optional[str],
        checking_assignment: bool,
    ) -> Optional[str]:
        if owner_membership_id is None:
            if checking_assignment and not tenant_context.has_permission(
                Permission.CRM_ASSIGN.value
            ):
                raise PermissionDeniedError(
                    "Missing permission to unassign opportunity ownership.",
                    details={"permission": Permission.CRM_ASSIGN.value},
                )
            return None

        if checking_assignment:
            if (
                owner_membership_id != tenant_context.membership_id
                and not tenant_context.has_permission(Permission.CRM_ASSIGN.value)
            ):
                raise PermissionDeniedError(
                    "Missing permission to assign opportunities to another owner.",
                    details={"permission": Permission.CRM_ASSIGN.value},
                )
            if (
                not scope.unrestricted
                and scope.team_scope
                and owner_membership_id not in scope.visible_owner_ids
            ):
                raise PermissionDeniedError(
                    "Managers can only assign opportunities to themselves or active members of their active teams."
                )

        row = self._orgs.get_scoped_membership_by_id(
            tenant_context, owner_membership_id
        )
        if row is None:
            raise ValidationError(
                "Owner membership does not belong to this organization."
            )
        membership, user = row
        if membership.status != "active" or not user.is_active:
            raise ValidationError(
                "Owner membership must be active within this organization."
            )
        return membership.id

    def _validate_assigned_team(
        self,
        tenant_context: TenantContext,
        *,
        scope: _OpportunityVisibilityScope,
        assigned_team_id: Optional[str],
        checking_assignment: bool,
    ) -> Optional[str]:
        if assigned_team_id is None:
            return None

        if checking_assignment and not tenant_context.has_permission(
            Permission.CRM_ASSIGN.value
        ):
            raise PermissionDeniedError(
                "Missing permission to assign an opportunity to a team.",
                details={"permission": Permission.CRM_ASSIGN.value},
            )

        team = self._teams.get_team_by_id(tenant_context, assigned_team_id)
        if team is None:
            raise ValidationError("Assigned team does not belong to this organization.")
        if team.status != "active":
            raise ValidationError("Cannot assign an opportunity to an inactive team.")

        if (
            checking_assignment
            and not scope.unrestricted
            and scope.team_scope
            and team.id not in scope.visible_team_ids
        ):
            raise PermissionDeniedError(
                "Managers can only assign opportunities to active teams they belong to."
            )
        return team.id

    def _validate_related_account(
        self, tenant_context: TenantContext, account_id: Optional[str]
    ) -> Optional[str]:
        if account_id is None:
            return None
        account = self._crm.get_account_by_id(tenant_context, account_id)
        if account is None:
            raise ValidationError("Referenced account does not belong to this organization.")
        if account.status != "active":
            raise ValidationError("Referenced account is archived and cannot be linked.")
        return account.id

    def _validate_related_contact(
        self, tenant_context: TenantContext, contact_id: Optional[str]
    ) -> Optional[str]:
        if contact_id is None:
            return None
        contact = self._crm.get_contact_by_id(tenant_context, contact_id)
        if contact is None:
            raise ValidationError("Referenced contact does not belong to this organization.")
        if contact.status != "active":
            raise ValidationError("Referenced contact is archived and cannot be linked.")
        return contact.id

    def _validate_related_lead(
        self, tenant_context: TenantContext, lead_id: Optional[str]
    ) -> Optional[str]:
        if lead_id is None:
            return None
        lead = self._crm.get_lead_by_id(tenant_context, lead_id)
        if lead is None:
            raise ValidationError("Referenced lead does not belong to this organization.")
        if lead.status != "active":
            raise ValidationError("Referenced lead is archived and cannot be linked.")
        lead_scope = self._lead_svc._resolve_visibility_scope(tenant_context)
        if not self._lead_svc._is_lead_visible(lead_scope, lead):
            raise PermissionDeniedError(
                "You do not have permission to associate a lead outside your assigned scope."
            )
        return lead.id

    def _resolve_pipeline_and_stage(
        self,
        tenant_context: TenantContext,
        *,
        pipeline_id: Optional[str],
        stage_id: Optional[str],
        actor_user_id: Optional[str],
        correlation_id: str,
    ) -> tuple[PipelineModel, PipelineStageModel]:
        if pipeline_id is None:
            ensured = self._pipeline_svc.ensure_default_pipeline_in_transaction(
                tenant_context,
                actor_user_id=actor_user_id,
                correlation_id=correlation_id,
            )
            pipeline = ensured.pipeline
        else:
            pipeline = self._pipelines.get_pipeline_by_id(tenant_context, pipeline_id)
            if pipeline is None:
                raise ValidationError(
                    "Pipeline does not belong to this organization."
                )
            if pipeline.status != "active":
                raise ValidationError(
                    "Cannot assign an opportunity to an archived pipeline."
                )

        if stage_id is None:
            active_stages = self._pipelines.list_stages(
                tenant_context, pipeline_id=pipeline.id, include_inactive=False
            )
            if not active_stages:
                raise ValidationError(
                    "Selected pipeline has no active stages configured."
                )
            return pipeline, active_stages[0]

        stage = self._pipelines.get_stage_by_id(
            tenant_context, pipeline_id=pipeline.id, stage_id=stage_id
        )
        if stage is None:
            raise ValidationError(
                "Selected stage does not belong to the specified pipeline."
            )
        if not stage.is_active:
            raise ValidationError(
                "Cannot transition or assign an opportunity to an inactive stage."
            )
        return pipeline, stage

    @staticmethod
    def _validate_stage_requirements(
        *,
        stage: PipelineStageModel,
        description: Optional[str],
        amount: Any,
        currency_code: Optional[str],
        expected_close_date: Optional[date],
        account_id: Optional[str],
        contact_id: Optional[str],
        lead_id: Optional[str],
        lost_reason: Optional[str],
        custom_fields_map: dict[str, Any],
    ) -> None:
        missing: list[str] = []
        core_values: dict[str, Any] = {
            "description": description,
            "amount": amount,
            "currency_code": currency_code,
            "expected_close_date": expected_close_date,
            "account_id": account_id,
            "contact_id": contact_id,
            "lead_id": lead_id,
        }
        for req in stage.required_fields_json or []:
            if req.startswith("custom_fields."):
                cf_key = req.split(".", 1)[1]
                val = custom_fields_map.get(cf_key)
                if val is None or val == "" or val == []:
                    missing.append(req)
            else:
                val = core_values.get(req)
                if val is None or (isinstance(val, str) and not val.strip()):
                    missing.append(req)

        if stage.requires_lost_reason:
            if not lost_reason or not lost_reason.strip():
                if "lost_reason" not in missing:
                    missing.append("lost_reason")

        if missing:
            raise ValidationError(
                f"Stage '{stage.name}' requires missing fields: {', '.join(missing)}.",
                details={"missing_fields": missing, "stage_id": stage.id},
            )

    def _hydrate_details(
        self,
        tenant_context: TenantContext,
        opportunities: list[OpportunityModel],
    ) -> list[OpportunityWithDetails]:
        if not opportunities:
            return []
        pipelines = self._pipelines.list_pipelines(tenant_context, include_archived=True)
        pipeline_map = {p.id: p for p in pipelines}
        stages_by_pipe = self._pipelines.list_stages_bulk(
            tenant_context, pipeline_ids=list(pipeline_map.keys())
        )
        stage_map: dict[str, PipelineStageModel] = {}
        for stage_list in stages_by_pipe.values():
            for st in stage_list:
                stage_map[st.id] = st

        cf_bulk = self._custom_fields.load_values_map_bulk(
            tenant_context,
            entity_type="opportunity",
            record_ids=[o.id for o in opportunities],
        )
        result: list[OpportunityWithDetails] = []
        for opp in opportunities:
            pipe = pipeline_map.get(opp.pipeline_id)
            st = stage_map.get(opp.stage_id)
            result.append(
                OpportunityWithDetails(
                    opportunity=opp,
                    pipeline_name=pipe.name if pipe else None,
                    stage_name=st.name if st else None,
                    stage_category=st.stage_category if st else None,
                    custom_fields=cf_bulk.get(opp.id, {}),
                )
            )
        return result

    def create_opportunity(
        self,
        tenant_context: TenantContext,
        *,
        actor_user_id: str,
        correlation_id: str,
        title: str,
        description: Optional[str] = None,
        pipeline_id: Optional[str] = None,
        stage_id: Optional[str] = None,
        amount: Any = None,
        currency_code: Optional[str] = None,
        expected_close_date: Optional[date] = None,
        lost_reason: Optional[str] = None,
        owner_membership_id: Any = _UNSET,
        assigned_team_id: Any = _UNSET,
        account_id: Optional[str] = None,
        contact_id: Optional[str] = None,
        lead_id: Optional[str] = None,
        custom_fields: Optional[dict[str, Any]] = None,
    ) -> OpportunityWithDetails:
        self._require_permission(tenant_context, Permission.CRM_WRITE)

        cleaned_title = title.strip()
        if not cleaned_title or len(cleaned_title) > 200:
            raise ValidationError("Opportunity title must be between 1 and 200 characters.")
        cleaned_desc = description.strip() if description and description.strip() else None
        normalized_amount = normalize_optional_amount(amount)
        normalized_currency = normalize_currency_code(currency_code)
        cleaned_lost_reason = (
            lost_reason.strip() if lost_reason and lost_reason.strip() else None
        )

        self._orgs.lock_organization_for_update(tenant_context)
        scope = self._resolve_visibility_scope(tenant_context)

        explicit_owner_passed = owner_membership_id is not _UNSET
        resolved_owner = (
            tenant_context.membership_id
            if owner_membership_id is _UNSET
            else owner_membership_id
        )
        validated_owner = self._validate_owner_membership(
            tenant_context,
            scope=scope,
            owner_membership_id=resolved_owner,
            checking_assignment=explicit_owner_passed,
        )

        explicit_team_passed = (
            assigned_team_id is not _UNSET and assigned_team_id is not None
        )
        resolved_team = None if assigned_team_id is _UNSET else assigned_team_id
        validated_team = self._validate_assigned_team(
            tenant_context,
            scope=scope,
            assigned_team_id=resolved_team,
            checking_assignment=explicit_team_passed,
        )

        validated_account = self._validate_related_account(tenant_context, account_id)
        validated_contact = self._validate_related_contact(tenant_context, contact_id)
        validated_lead = self._validate_related_lead(tenant_context, lead_id)

        pipeline, stage = self._resolve_pipeline_and_stage(
            tenant_context,
            pipeline_id=pipeline_id,
            stage_id=stage_id,
            actor_user_id=actor_user_id,
            correlation_id=correlation_id,
        )

        closed_at = utc_now() if stage.stage_category in {"won", "lost"} else None

        try:
            opp = self._opps.create_opportunity(
                tenant_context,
                title=cleaned_title,
                description=cleaned_desc,
                pipeline_id=pipeline.id,
                stage_id=stage.id,
                amount=normalized_amount,
                currency_code=normalized_currency,
                expected_close_date=expected_close_date,
                lost_reason=cleaned_lost_reason,
                closed_at=closed_at,
                owner_membership_id=validated_owner,
                assigned_team_id=validated_team,
                account_id=validated_account,
                contact_id=validated_contact,
                lead_id=validated_lead,
                created_by_user_id=actor_user_id,
            )
            self._session.flush()

            cf_map = self._custom_fields.apply_values_in_transaction(
                tenant_context,
                entity_type="opportunity",
                record_id=opp.id,
                custom_fields_payload=custom_fields,
                is_create=True,
            )

            self._validate_stage_requirements(
                stage=stage,
                description=opp.description,
                amount=opp.amount,
                currency_code=opp.currency_code,
                expected_close_date=opp.expected_close_date,
                account_id=opp.account_id,
                contact_id=opp.contact_id,
                lead_id=opp.lead_id,
                lost_reason=opp.lost_reason,
                custom_fields_map=cf_map,
            )

            self._audit.record(
                event_type="crm.opportunity.created",
                outcome="success",
                correlation_id=correlation_id,
                organization_id=tenant_context.organization_id,
                actor_user_id=actor_user_id,
                target_type="opportunity",
                target_id=opp.id,
                metadata={
                    "title": opp.title,
                    "pipeline_id": pipeline.id,
                    "pipeline_name": pipeline.name,
                    "stage_id": stage.id,
                    "stage_name": stage.name,
                    "owner_membership_id": opp.owner_membership_id,
                    "assigned_team_id": opp.assigned_team_id,
                    "account_id": opp.account_id,
                    "contact_id": opp.contact_id,
                    "lead_id": opp.lead_id,
                },
            )
            self._session.commit()
        except Exception:
            self._session.rollback()
            raise
        self._session.refresh(opp)
        return OpportunityWithDetails(
            opportunity=opp,
            pipeline_name=pipeline.name,
            stage_name=stage.name,
            stage_category=stage.stage_category,
            custom_fields=cf_map,
        )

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
        search: Optional[str] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[OpportunityWithDetails], int]:
        self._require_permission(tenant_context, Permission.CRM_READ)
        scope = self._resolve_visibility_scope(tenant_context)
        opportunities, total = self._opps.list_opportunities(
            tenant_context,
            status=status,
            pipeline_id=pipeline_id,
            stage_id=stage_id,
            owner_membership_id=owner_membership_id,
            assigned_team_id=assigned_team_id,
            account_id=account_id,
            contact_id=contact_id,
            lead_id=lead_id,
            unrestricted_scope=scope.unrestricted,
            team_scope_only=scope.team_scope,
            actor_membership_id=scope.actor_membership_id,
            visible_owner_membership_ids=scope.visible_owner_ids,
            visible_team_ids=scope.visible_team_ids,
            search=search,
            limit=limit,
            offset=offset,
        )
        return self._hydrate_details(tenant_context, opportunities), total

    def get_opportunity(
        self,
        tenant_context: TenantContext,
        *,
        actor_user_id: str,
        correlation_id: str,
        opportunity_id: str,
    ) -> OpportunityWithDetails:
        self._require_permission(tenant_context, Permission.CRM_READ)
        opp, _ = self._require_visible_opportunity(
            tenant_context,
            actor_user_id=actor_user_id,
            correlation_id=correlation_id,
            opportunity_id=opportunity_id,
            action="read",
        )
        return self._hydrate_details(tenant_context, [opp])[0]

    def update_opportunity(
        self,
        tenant_context: TenantContext,
        *,
        actor_user_id: str,
        correlation_id: str,
        opportunity_id: str,
        fields_set: set[str],
        title: Optional[str] = None,
        description: Optional[str] = None,
        pipeline_id: Optional[str] = None,
        stage_id: Optional[str] = None,
        amount: Any = None,
        currency_code: Optional[str] = None,
        expected_close_date: Optional[date] = None,
        lost_reason: Optional[str] = None,
        owner_membership_id: Optional[str] = None,
        assigned_team_id: Optional[str] = None,
        account_id: Optional[str] = None,
        contact_id: Optional[str] = None,
        lead_id: Optional[str] = None,
        custom_fields: Optional[dict[str, Any]] = None,
    ) -> OpportunityWithDetails:
        self._require_permission(tenant_context, Permission.CRM_WRITE)
        self._orgs.lock_organization_for_update(tenant_context)
        opp, scope = self._require_visible_opportunity(
            tenant_context,
            actor_user_id=actor_user_id,
            correlation_id=correlation_id,
            opportunity_id=opportunity_id,
            action="update",
        )
        if opp.status != "active":
            raise ConflictError("Archived opportunities cannot be edited.")

        prev_pipeline_id = opp.pipeline_id
        prev_stage_id = opp.stage_id
        prev_pipeline = self._pipelines.get_pipeline_by_id(tenant_context, prev_pipeline_id)
        prev_stage = self._pipelines.get_stage_by_id(
            tenant_context, pipeline_id=prev_pipeline_id, stage_id=prev_stage_id
        )

        if "title" in fields_set:
            if not title or not title.strip() or len(title.strip()) > 200:
                raise ValidationError(
                    "Opportunity title must be between 1 and 200 characters."
                )
            opp.title = title.strip()
        if "description" in fields_set:
            opp.description = (
                description.strip() if description and description.strip() else None
            )
        if "amount" in fields_set:
            opp.amount = normalize_optional_amount(amount)
        if "currency_code" in fields_set:
            opp.currency_code = normalize_currency_code(currency_code)
        if "expected_close_date" in fields_set:
            opp.expected_close_date = expected_close_date
        if "lost_reason" in fields_set:
            opp.lost_reason = (
                lost_reason.strip() if lost_reason and lost_reason.strip() else None
            )

        if "account_id" in fields_set:
            opp.account_id = self._validate_related_account(tenant_context, account_id)
        if "contact_id" in fields_set:
            opp.contact_id = self._validate_related_contact(tenant_context, contact_id)
        if "lead_id" in fields_set:
            opp.lead_id = self._validate_related_lead(tenant_context, lead_id)

        previous_owner_membership_id = opp.owner_membership_id
        if "owner_membership_id" in fields_set and owner_membership_id != opp.owner_membership_id:
            opp.owner_membership_id = self._validate_owner_membership(
                tenant_context,
                scope=scope,
                owner_membership_id=owner_membership_id,
                checking_assignment=True,
            )

        previous_assigned_team_id = opp.assigned_team_id
        if "assigned_team_id" in fields_set and assigned_team_id != opp.assigned_team_id:
            if not tenant_context.has_permission(Permission.CRM_ASSIGN.value):
                raise PermissionDeniedError(
                    "Missing permission to reassign opportunity team.",
                    details={"permission": Permission.CRM_ASSIGN.value},
                )
            opp.assigned_team_id = self._validate_assigned_team(
                tenant_context,
                scope=scope,
                assigned_team_id=assigned_team_id,
                checking_assignment=True,
            )

        target_pipeline = prev_pipeline
        target_stage = prev_stage
        pipeline_changed = (
            "pipeline_id" in fields_set
            and pipeline_id is not None
            and pipeline_id != opp.pipeline_id
        )
        stage_changed = (
            "stage_id" in fields_set
            and stage_id is not None
            and stage_id != opp.stage_id
        )

        if pipeline_changed and "stage_id" not in fields_set:
            raise ValidationError(
                "Changing pipeline_id requires specifying an active target stage_id in the new pipeline."
            )

        if "pipeline_id" in fields_set and pipeline_id is None:
            raise ValidationError("pipeline_id cannot be null.")
        if "stage_id" in fields_set and stage_id is None:
            raise ValidationError("stage_id cannot be null.")

        if pipeline_changed or stage_changed:
            resolved_pipe_id = pipeline_id if "pipeline_id" in fields_set else opp.pipeline_id
            resolved_stage_id = stage_id if "stage_id" in fields_set else opp.stage_id
            target_pipeline, target_stage = self._resolve_pipeline_and_stage(
                tenant_context,
                pipeline_id=resolved_pipe_id,
                stage_id=resolved_stage_id,
                actor_user_id=actor_user_id,
                correlation_id=correlation_id,
            )
            opp.pipeline_id = target_pipeline.id
            opp.stage_id = target_stage.id
            if target_stage.stage_category in {"won", "lost"}:
                if opp.closed_at is None:
                    opp.closed_at = utc_now()
            else:
                opp.closed_at = None

        try:
            opp.updated_at = utc_now()
            self._session.flush()

            cf_map = self._custom_fields.apply_values_in_transaction(
                tenant_context,
                entity_type="opportunity",
                record_id=opp.id,
                custom_fields_payload=custom_fields if "custom_fields" in fields_set else None,
                is_create=False,
            )

            if target_stage is not None and (
                pipeline_changed
                or stage_changed
                or target_stage.required_fields_json
                or target_stage.requires_lost_reason
            ):
                self._validate_stage_requirements(
                    stage=target_stage,
                    description=opp.description,
                    amount=opp.amount,
                    currency_code=opp.currency_code,
                    expected_close_date=opp.expected_close_date,
                    account_id=opp.account_id,
                    contact_id=opp.contact_id,
                    lead_id=opp.lead_id,
                    lost_reason=opp.lost_reason,
                    custom_fields_map=cf_map,
                )

            audit_metadata: dict[str, Any] = {"updated_fields": sorted(fields_set)}
            if "owner_membership_id" in fields_set:
                audit_metadata["previous_owner_membership_id"] = previous_owner_membership_id
                audit_metadata["new_owner_membership_id"] = opp.owner_membership_id
            if "assigned_team_id" in fields_set:
                audit_metadata["previous_assigned_team_id"] = previous_assigned_team_id
                audit_metadata["new_assigned_team_id"] = opp.assigned_team_id

            self._audit.record(
                event_type="crm.opportunity.updated",
                outcome="success",
                correlation_id=correlation_id,
                organization_id=tenant_context.organization_id,
                actor_user_id=actor_user_id,
                target_type="opportunity",
                target_id=opp.id,
                metadata=audit_metadata,
            )

            if pipeline_changed or stage_changed:
                self._audit.record(
                    event_type="crm.opportunity.stage_changed",
                    outcome="success",
                    correlation_id=correlation_id,
                    organization_id=tenant_context.organization_id,
                    actor_user_id=actor_user_id,
                    target_type="opportunity",
                    target_id=opp.id,
                    metadata={
                        "previous_pipeline_id": prev_pipeline_id,
                        "previous_pipeline_name": prev_pipeline.name if prev_pipeline else None,
                        "new_pipeline_id": target_pipeline.id if target_pipeline else opp.pipeline_id,
                        "new_pipeline_name": target_pipeline.name if target_pipeline else None,
                        "previous_stage_id": prev_stage_id,
                        "previous_stage_name": prev_stage.name if prev_stage else None,
                        "new_stage_id": target_stage.id if target_stage else opp.stage_id,
                        "new_stage_name": target_stage.name if target_stage else None,
                        "lost_reason": opp.lost_reason,
                    },
                )

            self._session.commit()
        except Exception:
            self._session.rollback()
            raise
        self._session.refresh(opp)
        return OpportunityWithDetails(
            opportunity=opp,
            pipeline_name=target_pipeline.name if target_pipeline else None,
            stage_name=target_stage.name if target_stage else None,
            stage_category=target_stage.stage_category if target_stage else None,
            custom_fields=cf_map,
        )

    def transition_stage(
        self,
        tenant_context: TenantContext,
        *,
        actor_user_id: str,
        correlation_id: str,
        opportunity_id: str,
        stage_id: str,
        pipeline_id: Optional[str] = None,
        fields_set: Optional[set[str]] = None,
        amount: Any = None,
        currency_code: Optional[str] = None,
        expected_close_date: Optional[date] = None,
        lost_reason: Optional[str] = None,
        description: Optional[str] = None,
        custom_fields: Optional[dict[str, Any]] = None,
    ) -> OpportunityWithDetails:
        self._require_permission(tenant_context, Permission.CRM_WRITE)
        self._orgs.lock_organization_for_update(tenant_context)
        opp, _ = self._require_visible_opportunity(
            tenant_context,
            actor_user_id=actor_user_id,
            correlation_id=correlation_id,
            opportunity_id=opportunity_id,
            action="transition",
        )
        if opp.status != "active":
            raise ConflictError("Archived opportunities cannot transition stages.")

        supplied = fields_set or set()
        prev_pipeline_id = opp.pipeline_id
        prev_stage_id = opp.stage_id
        prev_pipeline = self._pipelines.get_pipeline_by_id(tenant_context, prev_pipeline_id)
        prev_stage = self._pipelines.get_stage_by_id(
            tenant_context, pipeline_id=prev_pipeline_id, stage_id=prev_stage_id
        )

        target_pipeline_id = pipeline_id if pipeline_id is not None else opp.pipeline_id
        target_pipeline, target_stage = self._resolve_pipeline_and_stage(
            tenant_context,
            pipeline_id=target_pipeline_id,
            stage_id=stage_id,
            actor_user_id=actor_user_id,
            correlation_id=correlation_id,
        )

        try:
            if "amount" in supplied:
                opp.amount = normalize_optional_amount(amount)
            if "currency_code" in supplied:
                opp.currency_code = normalize_currency_code(currency_code)
            if "expected_close_date" in supplied:
                opp.expected_close_date = expected_close_date
            if "description" in supplied:
                opp.description = (
                    description.strip() if description and description.strip() else None
                )
            if "lost_reason" in supplied:
                opp.lost_reason = (
                    lost_reason.strip() if lost_reason and lost_reason.strip() else None
                )

            opp.pipeline_id = target_pipeline.id
            opp.stage_id = target_stage.id
            if target_stage.stage_category in {"won", "lost"}:
                if opp.closed_at is None or target_stage.id != prev_stage_id:
                    opp.closed_at = utc_now()
            else:
                opp.closed_at = None
            opp.updated_at = utc_now()
            self._session.flush()

            cf_map = self._custom_fields.apply_values_in_transaction(
                tenant_context,
                entity_type="opportunity",
                record_id=opp.id,
                custom_fields_payload=custom_fields if "custom_fields" in supplied else None,
                is_create=False,
            )

            self._validate_stage_requirements(
                stage=target_stage,
                description=opp.description,
                amount=opp.amount,
                currency_code=opp.currency_code,
                expected_close_date=opp.expected_close_date,
                account_id=opp.account_id,
                contact_id=opp.contact_id,
                lead_id=opp.lead_id,
                lost_reason=opp.lost_reason,
                custom_fields_map=cf_map,
            )

            self._audit.record(
                event_type="crm.opportunity.stage_changed",
                outcome="success",
                correlation_id=correlation_id,
                organization_id=tenant_context.organization_id,
                actor_user_id=actor_user_id,
                target_type="opportunity",
                target_id=opp.id,
                metadata={
                    "previous_pipeline_id": prev_pipeline_id,
                    "previous_pipeline_name": prev_pipeline.name if prev_pipeline else None,
                    "new_pipeline_id": target_pipeline.id,
                    "new_pipeline_name": target_pipeline.name,
                    "previous_stage_id": prev_stage_id,
                    "previous_stage_name": prev_stage.name if prev_stage else None,
                    "new_stage_id": target_stage.id,
                    "new_stage_name": target_stage.name,
                    "new_stage_category": target_stage.stage_category,
                    "lost_reason": opp.lost_reason,
                },
            )
            self._session.commit()
        except Exception:
            self._session.rollback()
            raise
        self._session.refresh(opp)
        return OpportunityWithDetails(
            opportunity=opp,
            pipeline_name=target_pipeline.name,
            stage_name=target_stage.name,
            stage_category=target_stage.stage_category,
            custom_fields=cf_map,
        )

    def archive_opportunity(
        self,
        tenant_context: TenantContext,
        *,
        actor_user_id: str,
        correlation_id: str,
        opportunity_id: str,
    ) -> OpportunityWithDetails:
        self._require_permission(tenant_context, Permission.CRM_ARCHIVE)
        opp, _ = self._require_visible_opportunity(
            tenant_context,
            actor_user_id=actor_user_id,
            correlation_id=correlation_id,
            opportunity_id=opportunity_id,
            action="archive",
        )
        if opp.status != "archived":
            now = utc_now()
            opp.status = "archived"
            opp.archived_at = now
            opp.updated_at = now
            self._audit.record(
                event_type="crm.opportunity.archived",
                outcome="success",
                correlation_id=correlation_id,
                organization_id=tenant_context.organization_id,
                actor_user_id=actor_user_id,
                target_type="opportunity",
                target_id=opp.id,
                metadata={
                    "title": opp.title,
                    "pipeline_id": opp.pipeline_id,
                    "stage_id": opp.stage_id,
                },
            )
            self._session.commit()
            self._session.refresh(opp)
        return self._hydrate_details(tenant_context, [opp])[0]

    def list_opportunity_history(
        self,
        tenant_context: TenantContext,
        *,
        actor_user_id: str,
        correlation_id: str,
        opportunity_id: str,
    ) -> list[AuditEventModel]:
        self._require_permission(tenant_context, Permission.CRM_READ)
        opp, _ = self._require_visible_opportunity(
            tenant_context,
            actor_user_id=actor_user_id,
            correlation_id=correlation_id,
            opportunity_id=opportunity_id,
            action="history",
        )
        return self._audit.list_for_target(
            organization_id=tenant_context.organization_id,
            target_type="opportunity",
            target_id=opp.id,
        )
