"""Application service for tenant-scoped Leads with role/team visibility and custom fields."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Optional

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.modules.audit.adapters.audit_repository import SqlAlchemyAuditRepository
from backend.modules.audit.adapters.models import AuditEventModel
from backend.modules.crm.adapters.crm_repository import SqlAlchemyCrmRepository
from backend.modules.crm.adapters.models import LeadModel
from backend.modules.crm.application.custom_field_service import CustomFieldService
from backend.modules.crm.application.duplicate_rule_service import DuplicateRuleService
from backend.modules.crm.domain.validators import (
    normalize_lead_status,
    normalize_optional_email,
    normalize_optional_phone,
    normalize_optional_website,
    normalize_phone_for_dedup,
    validate_lead_status_transition,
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
class LeadWithCustomFields:
    lead: LeadModel
    custom_fields: dict[str, Any]


@dataclass(frozen=True)
class _LeadVisibilityScope:
    unrestricted: bool
    team_scope: bool
    actor_membership_id: Optional[str]
    visible_team_ids: set[str]
    visible_owner_ids: set[str]


class LeadService:
    """Service coordinating Lead CRUD, lifecycle, team/owner scope, and custom fields."""

    def __init__(self, session: Session) -> None:
        self._session = session
        self._crm = SqlAlchemyCrmRepository(session)
        self._orgs = SqlAlchemyOrganizationRepository(session)
        self._teams = SqlAlchemyTeamRepository(session)
        self._custom_fields = CustomFieldService(session)
        self._duplicate_rules = DuplicateRuleService(session)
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
    ) -> _LeadVisibilityScope:
        if tenant_context.has_permission(Permission.CRM_SCOPE_ORG.value):
            return _LeadVisibilityScope(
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
                return _LeadVisibilityScope(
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
            return _LeadVisibilityScope(
                unrestricted=False,
                team_scope=True,
                actor_membership_id=membership_id,
                visible_team_ids=actor_teams,
                visible_owner_ids=visible_owners,
            )

        return _LeadVisibilityScope(
            unrestricted=False,
            team_scope=False,
            actor_membership_id=membership_id,
            visible_team_ids=actor_teams,
            visible_owner_ids={membership_id} if membership_id else set(),
        )

    @staticmethod
    def _is_lead_visible(scope: _LeadVisibilityScope, lead: LeadModel) -> bool:
        if scope.unrestricted:
            return True
        if scope.team_scope:
            if (
                lead.assigned_team_id is not None
                and lead.assigned_team_id in scope.visible_team_ids
            ):
                return True
            if (
                lead.assigned_team_id is None
                and lead.owner_membership_id is not None
                and lead.owner_membership_id in scope.visible_owner_ids
            ):
                return True
            return False

        if (
            scope.actor_membership_id is not None
            and lead.owner_membership_id == scope.actor_membership_id
        ):
            return True
        if (
            lead.owner_membership_id is None
            and lead.assigned_team_id is not None
            and lead.assigned_team_id in scope.visible_team_ids
        ):
            return True
        return False

    def _require_visible_lead(
        self,
        tenant_context: TenantContext,
        *,
        actor_user_id: str,
        correlation_id: str,
        lead_id: str,
        action: str,
    ) -> tuple[LeadModel, _LeadVisibilityScope]:
        lead = self._crm.get_lead_by_id(tenant_context, lead_id)
        if lead is None:
            raise ResourceNotFoundError("Lead not found.")

        scope = self._resolve_visibility_scope(tenant_context)
        if not self._is_lead_visible(scope, lead):
            self._audit.record(
                event_type="crm.lead.access.denied",
                outcome="denied",
                correlation_id=correlation_id,
                organization_id=tenant_context.organization_id,
                actor_user_id=actor_user_id,
                target_type="lead",
                target_id=lead.id,
                metadata={"action": action},
            )
            self._session.commit()
            raise PermissionDeniedError(
                "You do not have permission to access this lead outside your assigned scope."
            )
        return lead, scope

    def _validate_owner_membership(
        self,
        tenant_context: TenantContext,
        *,
        scope: _LeadVisibilityScope,
        owner_membership_id: Optional[str],
        checking_assignment: bool,
    ) -> Optional[str]:
        if owner_membership_id is None:
            if checking_assignment and not tenant_context.has_permission(
                Permission.CRM_ASSIGN.value
            ):
                raise PermissionDeniedError(
                    "Missing permission to unassign lead ownership.",
                    details={"permission": Permission.CRM_ASSIGN.value},
                )
            return None

        if checking_assignment:
            if (
                owner_membership_id != tenant_context.membership_id
                and not tenant_context.has_permission(Permission.CRM_ASSIGN.value)
            ):
                raise PermissionDeniedError(
                    "Missing permission to assign leads to another owner.",
                    details={"permission": Permission.CRM_ASSIGN.value},
                )
            if (
                not scope.unrestricted
                and scope.team_scope
                and owner_membership_id not in scope.visible_owner_ids
            ):
                raise PermissionDeniedError(
                    "Managers can only assign leads to themselves or active members of their active teams."
                )

        row = self._orgs.get_scoped_membership_by_id(tenant_context, owner_membership_id)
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
        scope: _LeadVisibilityScope,
        assigned_team_id: Optional[str],
        checking_assignment: bool,
    ) -> Optional[str]:
        if assigned_team_id is None:
            return None

        team = self._teams.get_team_by_id(tenant_context, assigned_team_id)
        if team is None:
            raise ValidationError("Assigned team does not belong to this organization.")
        if team.status != "active":
            raise ConflictError("Cannot assign leads to an inactive team.")

        if checking_assignment:
            has_assign = tenant_context.has_permission(Permission.CRM_ASSIGN.value)
            if not has_assign and team.id not in scope.visible_team_ids:
                raise PermissionDeniedError(
                    "Missing permission to assign leads outside your active teams.",
                    details={"permission": Permission.CRM_ASSIGN.value},
                )
            if not scope.unrestricted and scope.team_scope and team.id not in scope.visible_team_ids:
                raise PermissionDeniedError(
                    "Managers can only assign leads to their active teams."
                )
        return team.id

    def create_lead(
        self,
        tenant_context: TenantContext,
        *,
        actor_user_id: str,
        correlation_id: str,
        first_name: str,
        last_name: Optional[str] = None,
        display_name: Optional[str] = None,
        company_name: Optional[str] = None,
        email: Optional[str] = None,
        phone: Optional[str] = None,
        alternate_phone: Optional[str] = None,
        website: Optional[str] = None,
        industry: Optional[str] = None,
        source: Optional[str] = None,
        lead_status: str = "new",
        description: Optional[str] = None,
        owner_membership_id: Any = _UNSET,
        assigned_team_id: Any = _UNSET,
        custom_fields: Optional[dict[str, Any]] = None,
    ) -> LeadWithCustomFields:
        self._require_permission(tenant_context, Permission.CRM_WRITE)

        cleaned_first = first_name.strip()
        if not cleaned_first or len(cleaned_first) > 120:
            raise ValidationError("first_name must be between 1 and 120 characters.")
        cleaned_last = last_name.strip() if last_name and last_name.strip() else None
        computed_display = (
            display_name.strip()
            if display_name and display_name.strip()
            else f"{cleaned_first} {cleaned_last or ''}".strip()
        )
        if len(computed_display) > 250:
            raise ValidationError("display_name must be 250 characters or fewer.")

        cleaned_company = (
            company_name.strip() if company_name and company_name.strip() else None
        )
        if cleaned_company and len(cleaned_company) > 200:
            raise ValidationError("company_name must be 200 characters or fewer.")

        cleaned_source = (
            source.strip().lower() if source and source.strip() else None
        )
        if cleaned_source and len(cleaned_source) > 64:
            raise ValidationError("source must be 64 characters or fewer.")

        normalized_lead_status = normalize_lead_status(lead_status)
        normalized_email = normalize_optional_email(email)
        normalized_phone = normalize_optional_phone(phone)
        dedup_phone = normalize_phone_for_dedup(normalized_phone)
        normalized_alternate_phone = normalize_optional_phone(alternate_phone)
        normalized_website = normalize_optional_website(website)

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

        explicit_team_passed = assigned_team_id is not _UNSET and assigned_team_id is not None
        resolved_team = None if assigned_team_id is _UNSET else assigned_team_id
        validated_team = self._validate_assigned_team(
            tenant_context,
            scope=scope,
            assigned_team_id=resolved_team,
            checking_assignment=explicit_team_passed,
        )

        enabled_rules = self._duplicate_rules.get_enabled_fields_for_entity(
            tenant_context, entity_type="lead"
        )

        if "email" in enabled_rules and normalized_email is not None:
            if self._crm.get_active_lead_by_email(tenant_context, normalized_email) is not None:
                raise ConflictError(
                    "An active lead with this email already exists in this organization.",
                    code="DUPLICATE_RECORD",
                    details={"entity_type": "lead", "match_field": "email"},
                )

        if "phone" in enabled_rules and dedup_phone is not None:
            if (
                self._crm.get_active_lead_by_normalized_phone(
                    tenant_context, dedup_phone
                )
                is not None
            ):
                raise ConflictError(
                    "An active lead with this phone number already exists in this organization.",
                    code="DUPLICATE_RECORD",
                    details={"entity_type": "lead", "match_field": "phone"},
                )

        lead = self._crm.create_lead(
            tenant_context,
            first_name=cleaned_first,
            last_name=cleaned_last,
            display_name=computed_display,
            company_name=cleaned_company,
            email=normalized_email,
            phone=normalized_phone,
            normalized_phone=dedup_phone,
            alternate_phone=normalized_alternate_phone,
            website=normalized_website,
            industry=industry.strip() if industry and industry.strip() else None,
            source=cleaned_source,
            lead_status=normalized_lead_status,
            description=description.strip() if description and description.strip() else None,
            owner_membership_id=validated_owner,
            assigned_team_id=validated_team,
            created_by_user_id=actor_user_id,
        )
        try:
            self._session.flush()
        except IntegrityError as exc:
            self._session.rollback()
            raise ConflictError(
                "An active lead with this email already exists in this organization.",
                code="DUPLICATE_RECORD",
                details={"entity_type": "lead", "match_field": "email"},
            ) from exc

        cf_map = self._custom_fields.apply_values_in_transaction(
            tenant_context,
            entity_type="lead",
            record_id=lead.id,
            custom_fields_payload=custom_fields,
            is_create=True,
        )

        self._audit.record(
            event_type="crm.lead.created",
            outcome="success",
            correlation_id=correlation_id,
            organization_id=tenant_context.organization_id,
            actor_user_id=actor_user_id,
            target_type="lead",
            target_id=lead.id,
            metadata={
                "display_name": lead.display_name,
                "lead_status": lead.lead_status,
                "source": lead.source,
                "owner_membership_id": lead.owner_membership_id,
                "assigned_team_id": lead.assigned_team_id,
            },
        )
        self._session.commit()
        self._session.refresh(lead)
        return LeadWithCustomFields(lead=lead, custom_fields=cf_map)

    def list_leads(
        self,
        tenant_context: TenantContext,
        *,
        status: Optional[str] = "active",
        lead_status: Optional[str] = None,
        source: Optional[str] = None,
        owner_membership_id: Optional[str] = None,
        assigned_team_id: Optional[str] = None,
        search: Optional[str] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[LeadWithCustomFields], int]:
        self._require_permission(tenant_context, Permission.CRM_READ)
        normalized_lead_status = (
            normalize_lead_status(lead_status) if lead_status else None
        )
        scope = self._resolve_visibility_scope(tenant_context)
        leads, total = self._crm.list_leads(
            tenant_context,
            status=status,
            lead_status=normalized_lead_status,
            source=source,
            owner_membership_id=owner_membership_id,
            assigned_team_id=assigned_team_id,
            unrestricted_scope=scope.unrestricted,
            team_scope_only=scope.team_scope,
            actor_membership_id=scope.actor_membership_id,
            visible_owner_membership_ids=scope.visible_owner_ids,
            visible_team_ids=scope.visible_team_ids,
            search=search,
            limit=limit,
            offset=offset,
        )
        cf_bulk = self._custom_fields.load_values_map_bulk(
            tenant_context,
            entity_type="lead",
            record_ids=[lead.id for lead in leads],
        )
        return (
            [
                LeadWithCustomFields(
                    lead=lead, custom_fields=cf_bulk.get(lead.id, {})
                )
                for lead in leads
            ],
            total,
        )

    def get_lead(
        self,
        tenant_context: TenantContext,
        *,
        actor_user_id: str,
        correlation_id: str,
        lead_id: str,
    ) -> LeadWithCustomFields:
        self._require_permission(tenant_context, Permission.CRM_READ)
        lead, _ = self._require_visible_lead(
            tenant_context,
            actor_user_id=actor_user_id,
            correlation_id=correlation_id,
            lead_id=lead_id,
            action="read",
        )
        cf_map = self._custom_fields.load_values_map(
            tenant_context, entity_type="lead", record_id=lead.id
        )
        return LeadWithCustomFields(lead=lead, custom_fields=cf_map)

    def update_lead(
        self,
        tenant_context: TenantContext,
        *,
        actor_user_id: str,
        correlation_id: str,
        lead_id: str,
        fields_set: set[str],
        first_name: Optional[str] = None,
        last_name: Optional[str] = None,
        display_name: Optional[str] = None,
        company_name: Optional[str] = None,
        email: Optional[str] = None,
        phone: Optional[str] = None,
        alternate_phone: Optional[str] = None,
        website: Optional[str] = None,
        industry: Optional[str] = None,
        source: Optional[str] = None,
        lead_status: Optional[str] = None,
        description: Optional[str] = None,
        owner_membership_id: Optional[str] = None,
        assigned_team_id: Optional[str] = None,
        custom_fields: Optional[dict[str, Any]] = None,
    ) -> LeadWithCustomFields:
        self._require_permission(tenant_context, Permission.CRM_WRITE)
        if "email" in fields_set or "phone" in fields_set:
            self._orgs.lock_organization_for_update(tenant_context)
        lead, scope = self._require_visible_lead(
            tenant_context,
            actor_user_id=actor_user_id,
            correlation_id=correlation_id,
            lead_id=lead_id,
            action="update",
        )
        if lead.status != "active":
            raise ConflictError("Archived leads cannot be edited.")

        if "first_name" in fields_set:
            if not first_name or not first_name.strip() or len(first_name.strip()) > 120:
                raise ValidationError("first_name must be between 1 and 120 characters.")
            lead.first_name = first_name.strip()
        if "last_name" in fields_set:
            lead.last_name = last_name.strip() if last_name and last_name.strip() else None
        if "display_name" in fields_set:
            if display_name and display_name.strip():
                if len(display_name.strip()) > 250:
                    raise ValidationError("display_name must be 250 characters or fewer.")
                lead.display_name = display_name.strip()
            else:
                lead.display_name = f"{lead.first_name} {lead.last_name or ''}".strip()
        elif "first_name" in fields_set or "last_name" in fields_set:
            lead.display_name = f"{lead.first_name} {lead.last_name or ''}".strip()

        if "company_name" in fields_set:
            lead.company_name = (
                company_name.strip() if company_name and company_name.strip() else None
            )
        enabled_rules = self._duplicate_rules.get_enabled_fields_for_entity(
            tenant_context, entity_type="lead"
        )
        previous_email = lead.email
        previous_dedup_phone = lead.normalized_phone or normalize_phone_for_dedup(
            lead.phone
        )

        if "email" in fields_set:
            normalized_email = normalize_optional_email(email)
            if (
                "email" in enabled_rules
                and normalized_email is not None
                and normalized_email != previous_email
            ):
                existing = self._crm.get_active_lead_by_email(
                    tenant_context, normalized_email, exclude_id=lead.id
                )
                if existing is not None:
                    raise ConflictError(
                        "An active lead with this email already exists in this organization.",
                        code="DUPLICATE_RECORD",
                        details={"entity_type": "lead", "match_field": "email"},
                    )
            lead.email = normalized_email
        if "phone" in fields_set:
            normalized_phone = normalize_optional_phone(phone)
            new_dedup_phone = normalize_phone_for_dedup(normalized_phone)
            if (
                "phone" in enabled_rules
                and new_dedup_phone is not None
                and new_dedup_phone != previous_dedup_phone
            ):
                existing_phone = self._crm.get_active_lead_by_normalized_phone(
                    tenant_context, new_dedup_phone, exclude_id=lead.id
                )
                if existing_phone is not None:
                    raise ConflictError(
                        "An active lead with this phone number already exists in this organization.",
                        code="DUPLICATE_RECORD",
                        details={"entity_type": "lead", "match_field": "phone"},
                    )
            lead.phone = normalized_phone
            lead.normalized_phone = new_dedup_phone
        if "alternate_phone" in fields_set:
            lead.alternate_phone = normalize_optional_phone(alternate_phone)
        if "website" in fields_set:
            lead.website = normalize_optional_website(website)
        if "industry" in fields_set:
            lead.industry = industry.strip() if industry and industry.strip() else None
        if "source" in fields_set:
            lead.source = source.strip().lower() if source and source.strip() else None
        if "description" in fields_set:
            lead.description = (
                description.strip() if description and description.strip() else None
            )

        previous_lead_status = lead.lead_status
        if "lead_status" in fields_set:
            if not lead_status:
                raise ValidationError("lead_status cannot be null or empty.")
            lead.lead_status = validate_lead_status_transition(
                lead.lead_status, lead_status
            )

        previous_owner_membership_id = lead.owner_membership_id
        if "owner_membership_id" in fields_set and owner_membership_id != lead.owner_membership_id:
            lead.owner_membership_id = self._validate_owner_membership(
                tenant_context,
                scope=scope,
                owner_membership_id=owner_membership_id,
                checking_assignment=True,
            )

        previous_assigned_team_id = lead.assigned_team_id
        if "assigned_team_id" in fields_set and assigned_team_id != lead.assigned_team_id:
            if not tenant_context.has_permission(Permission.CRM_ASSIGN.value):
                if assigned_team_id is None or assigned_team_id not in scope.visible_team_ids:
                    raise PermissionDeniedError(
                        "Missing permission to reassign lead team.",
                        details={"permission": Permission.CRM_ASSIGN.value},
                    )
            lead.assigned_team_id = self._validate_assigned_team(
                tenant_context,
                scope=scope,
                assigned_team_id=assigned_team_id,
                checking_assignment=True,
            )

        lead.updated_at = utc_now()
        try:
            self._session.flush()
        except IntegrityError as exc:
            self._session.rollback()
            raise ConflictError(
                "An active lead with this email already exists in this organization.",
                code="DUPLICATE_RECORD",
                details={"entity_type": "lead", "match_field": "email"},
            ) from exc

        cf_map = self._custom_fields.apply_values_in_transaction(
            tenant_context,
            entity_type="lead",
            record_id=lead.id,
            custom_fields_payload=custom_fields if "custom_fields" in fields_set else None,
            is_create=False,
        )

        audit_metadata: dict[str, Any] = {"updated_fields": sorted(fields_set)}
        if "owner_membership_id" in fields_set:
            audit_metadata["previous_owner_membership_id"] = previous_owner_membership_id
            audit_metadata["new_owner_membership_id"] = lead.owner_membership_id
        if "assigned_team_id" in fields_set:
            audit_metadata["previous_assigned_team_id"] = previous_assigned_team_id
            audit_metadata["new_assigned_team_id"] = lead.assigned_team_id
        if "lead_status" in fields_set:
            audit_metadata["previous_lead_status"] = previous_lead_status
            audit_metadata["new_lead_status"] = lead.lead_status

        self._audit.record(
            event_type="crm.lead.updated",
            outcome="success",
            correlation_id=correlation_id,
            organization_id=tenant_context.organization_id,
            actor_user_id=actor_user_id,
            target_type="lead",
            target_id=lead.id,
            metadata=audit_metadata,
        )
        self._session.commit()
        self._session.refresh(lead)
        return LeadWithCustomFields(lead=lead, custom_fields=cf_map)

    def archive_lead(
        self,
        tenant_context: TenantContext,
        *,
        actor_user_id: str,
        correlation_id: str,
        lead_id: str,
    ) -> LeadWithCustomFields:
        self._require_permission(tenant_context, Permission.CRM_ARCHIVE)
        lead, _ = self._require_visible_lead(
            tenant_context,
            actor_user_id=actor_user_id,
            correlation_id=correlation_id,
            lead_id=lead_id,
            action="archive",
        )

        if lead.status != "archived":
            now = utc_now()
            lead.status = "archived"
            lead.archived_at = now
            lead.updated_at = now
            self._audit.record(
                event_type="crm.lead.archived",
                outcome="success",
                correlation_id=correlation_id,
                organization_id=tenant_context.organization_id,
                actor_user_id=actor_user_id,
                target_type="lead",
                target_id=lead.id,
                metadata={
                    "display_name": lead.display_name,
                    "lead_status": lead.lead_status,
                },
            )
            self._session.commit()
            self._session.refresh(lead)

        cf_map = self._custom_fields.load_values_map(
            tenant_context, entity_type="lead", record_id=lead.id
        )
        return LeadWithCustomFields(lead=lead, custom_fields=cf_map)

    def list_lead_history(
        self,
        tenant_context: TenantContext,
        *,
        actor_user_id: str,
        correlation_id: str,
        lead_id: str,
    ) -> list[AuditEventModel]:
        self._require_permission(tenant_context, Permission.CRM_READ)
        lead, _ = self._require_visible_lead(
            tenant_context,
            actor_user_id=actor_user_id,
            correlation_id=correlation_id,
            lead_id=lead_id,
            action="history",
        )
        return self._audit.list_for_target(
            organization_id=tenant_context.organization_id,
            target_type="lead",
            target_id=lead.id,
        )
