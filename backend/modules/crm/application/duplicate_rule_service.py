"""Application service for tenant-configurable CRM duplicate rules (CRM-014 P0)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Optional

from sqlalchemy.orm import Session

from backend.modules.audit.adapters.audit_repository import SqlAlchemyAuditRepository
from backend.modules.crm.adapters.duplicate_rule_repository import (
    SqlAlchemyDuplicateRuleRepository,
)
from backend.modules.organization.adapters.repositories import (
    SqlAlchemyOrganizationRepository,
)
from backend.platform.authorization import Permission
from backend.platform.context import TenantContext
from backend.platform.errors import PermissionDeniedError, ValidationError


@dataclass(frozen=True)
class DuplicateRuleSpec:
    default_enabled: bool
    is_mandatory: bool


DUPLICATE_RULE_CATALOG: dict[tuple[str, str], DuplicateRuleSpec] = {
    ("lead", "email"): DuplicateRuleSpec(default_enabled=True, is_mandatory=True),
    ("lead", "phone"): DuplicateRuleSpec(default_enabled=False, is_mandatory=False),
    ("contact", "email"): DuplicateRuleSpec(default_enabled=True, is_mandatory=True),
    ("contact", "phone"): DuplicateRuleSpec(default_enabled=False, is_mandatory=False),
    ("account", "name"): DuplicateRuleSpec(default_enabled=False, is_mandatory=False),
}


@dataclass(frozen=True)
class EffectiveDuplicateRule:
    entity_type: str
    match_field: str
    is_enabled: bool
    default_enabled: bool
    is_mandatory: bool
    updated_at: Optional[datetime]


class DuplicateRuleService:
    """Manages per-tenant CRM duplicate prevention rules and safe defaults."""

    def __init__(self, session: Session) -> None:
        self._session = session
        self._repo = SqlAlchemyDuplicateRuleRepository(session)
        self._orgs = SqlAlchemyOrganizationRepository(session)
        self._audit = SqlAlchemyAuditRepository(session)

    def _compute_effective_rules(
        self, tenant_context: TenantContext
    ) -> list[EffectiveDuplicateRule]:
        stored_by_key = {
            (row.entity_type, row.match_field): row
            for row in self._repo.list_rules(tenant_context)
        }
        result: list[EffectiveDuplicateRule] = []
        for (entity_type, match_field), spec in sorted(DUPLICATE_RULE_CATALOG.items()):
            stored = stored_by_key.get((entity_type, match_field))
            is_enabled = (
                spec.default_enabled
                if stored is None
                else (True if spec.is_mandatory else bool(stored.is_enabled))
            )
            result.append(
                EffectiveDuplicateRule(
                    entity_type=entity_type,
                    match_field=match_field,
                    is_enabled=is_enabled,
                    default_enabled=spec.default_enabled,
                    is_mandatory=spec.is_mandatory,
                    updated_at=stored.updated_at if stored is not None else None,
                )
            )
        return result

    def get_rules(self, tenant_context: TenantContext) -> list[EffectiveDuplicateRule]:
        if not tenant_context.has_permission(Permission.CRM_DUPLICATE_RULES_READ.value):
            raise PermissionDeniedError(
                f"Missing required permission '{Permission.CRM_DUPLICATE_RULES_READ.value}'.",
                details={"permission": Permission.CRM_DUPLICATE_RULES_READ.value},
            )
        return self._compute_effective_rules(tenant_context)

    def get_enabled_fields_for_entity(
        self, tenant_context: TenantContext, *, entity_type: str
    ) -> set[str]:
        """Internal lookup returning enabled matching fields for a single entity type."""
        effective = self._compute_effective_rules(tenant_context)
        return {
            rule.match_field
            for rule in effective
            if rule.entity_type == entity_type and rule.is_enabled
        }

    def update_rules(
        self,
        tenant_context: TenantContext,
        *,
        actor_user_id: str,
        correlation_id: str,
        updates: list[tuple[str, str, bool]],
    ) -> list[EffectiveDuplicateRule]:
        if not tenant_context.has_permission(Permission.CRM_DUPLICATE_RULES_MANAGE.value):
            raise PermissionDeniedError(
                f"Missing required permission '{Permission.CRM_DUPLICATE_RULES_MANAGE.value}'.",
                details={"permission": Permission.CRM_DUPLICATE_RULES_MANAGE.value},
            )
        if not updates:
            raise ValidationError("At least one duplicate rule update must be provided.")

        seen_pairs: set[tuple[str, str]] = set()
        normalized_updates: list[tuple[str, str, bool]] = []
        for raw_entity, raw_field, is_enabled in updates:
            entity_type = raw_entity.strip().lower()
            match_field = raw_field.strip().lower()
            pair = (entity_type, match_field)
            spec = DUPLICATE_RULE_CATALOG.get(pair)
            if spec is None:
                raise ValidationError(
                    f"Unsupported duplicate rule '{entity_type}.{match_field}'.",
                    details={
                        "allowed_rules": [
                            f"{e}.{f}" for e, f in sorted(DUPLICATE_RULE_CATALOG)
                        ]
                    },
                )
            if pair in seen_pairs:
                raise ValidationError(
                    f"Duplicate entry for rule '{entity_type}.{match_field}' in request."
                )
            seen_pairs.add(pair)
            if spec.is_mandatory and not is_enabled:
                raise ValidationError(
                    f"Baseline duplicate rule '{entity_type}.{match_field}' cannot be disabled."
                )
            normalized_updates.append((entity_type, match_field, bool(is_enabled)))

        self._orgs.lock_organization_for_update(tenant_context)
        before_map = {
            (r.entity_type, r.match_field): r.is_enabled
            for r in self._compute_effective_rules(tenant_context)
        }
        changes: list[dict[str, object]] = []
        for entity_type, match_field, is_enabled in normalized_updates:
            prev = before_map[(entity_type, match_field)]
            self._repo.upsert_rule(
                tenant_context,
                entity_type=entity_type,
                match_field=match_field,
                is_enabled=is_enabled,
            )
            changes.append(
                {
                    "entity_type": entity_type,
                    "match_field": match_field,
                    "previous_enabled": prev,
                    "new_enabled": is_enabled,
                }
            )

        self._session.flush()
        self._audit.record(
            event_type="crm.duplicate_rule.updated",
            outcome="success",
            correlation_id=correlation_id,
            organization_id=tenant_context.organization_id,
            actor_user_id=actor_user_id,
            target_type="organization",
            target_id=tenant_context.organization_id,
            metadata={"changes": changes},
        )
        self._session.commit()
        return self._compute_effective_rules(tenant_context)
