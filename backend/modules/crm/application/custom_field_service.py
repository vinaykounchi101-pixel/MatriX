"""Application service for custom field definitions and entity custom field values."""

from __future__ import annotations

from typing import Any, Optional

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.modules.audit.adapters.audit_repository import SqlAlchemyAuditRepository
from backend.modules.crm.adapters.custom_field_repository import (
    SqlAlchemyCustomFieldRepository,
)
from backend.modules.crm.adapters.models import CustomFieldDefinitionModel
from backend.modules.crm.domain.custom_fields import (
    extract_custom_field_output_value,
    normalize_and_validate_custom_field_value,
    validate_definition_options,
    validate_entity_type,
    validate_field_key,
    validate_field_type,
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


class CustomFieldService:
    """Service coordinating tenant-scoped custom field schemas and value validation."""

    _VALUE_TARGET_ATTR_BY_ENTITY: dict[str, str] = {
        "account": "account_id",
        "contact": "contact_id",
        "lead": "lead_id",
        "opportunity": "opportunity_id",
    }

    def __init__(self, session: Session) -> None:
        self._session = session
        self._repo = SqlAlchemyCustomFieldRepository(session)
        self._audit = SqlAlchemyAuditRepository(session)

    @classmethod
    def _resolve_target_attr(cls, entity_type: str) -> str:
        target_attr = cls._VALUE_TARGET_ATTR_BY_ENTITY.get(entity_type)
        if target_attr is None:
            supported = ", ".join(sorted(cls._VALUE_TARGET_ATTR_BY_ENTITY))
            raise ValidationError(
                f"Custom-field value storage is not yet supported for entity_type '{entity_type}'. "
                f"Currently supported value targets: {supported}."
            )
        return target_attr

    @staticmethod
    def _require_permission(
        tenant_context: TenantContext,
        permission: Permission,
    ) -> None:
        if not tenant_context.has_permission(permission.value):
            raise PermissionDeniedError(
                f"Missing required permission '{permission.value}'.",
                details={"permission": permission.value},
            )

    def create_definition(
        self,
        tenant_context: TenantContext,
        *,
        actor_user_id: str,
        correlation_id: str,
        entity_type: str,
        field_key: str,
        label: str,
        field_type: str,
        is_required: bool = False,
        options: Optional[list[str]] = None,
    ) -> CustomFieldDefinitionModel:
        self._require_permission(tenant_context, Permission.CRM_FIELDS_MANAGE)

        normalized_entity = validate_entity_type(entity_type)
        normalized_key = validate_field_key(field_key)
        normalized_type = validate_field_type(field_type)
        cleaned_label = label.strip()
        if not cleaned_label or len(cleaned_label) > 120:
            raise ValidationError("label must be between 1 and 120 characters.")
        normalized_options = validate_definition_options(normalized_type, options)

        existing = self._repo.get_definition_by_key(
            tenant_context,
            entity_type=normalized_entity,
            field_key=normalized_key,
        )
        if existing is not None:
            raise ConflictError(
                f"Custom field '{normalized_key}' already exists for '{normalized_entity}'."
            )

        definition = self._repo.create_definition(
            tenant_context,
            entity_type=normalized_entity,
            field_key=normalized_key,
            label=cleaned_label,
            field_type=normalized_type,
            is_required=is_required,
            options_json=normalized_options,
        )
        try:
            self._session.flush()
        except IntegrityError as exc:
            self._session.rollback()
            raise ConflictError(
                f"Custom field '{normalized_key}' already exists for '{normalized_entity}'."
            ) from exc

        self._audit.record(
            event_type="crm.custom_field.created",
            outcome="success",
            correlation_id=correlation_id,
            organization_id=tenant_context.organization_id,
            actor_user_id=actor_user_id,
            target_type="custom_field_definition",
            target_id=definition.id,
            metadata={
                "entity_type": normalized_entity,
                "field_key": normalized_key,
                "field_type": normalized_type,
                "is_required": is_required,
            },
        )
        self._session.commit()
        self._session.refresh(definition)
        return definition

    def list_definitions(
        self,
        tenant_context: TenantContext,
        *,
        entity_type: Optional[str] = None,
        include_archived: bool = False,
    ) -> list[CustomFieldDefinitionModel]:
        self._require_permission(tenant_context, Permission.CRM_FIELDS_READ)
        normalized_entity = (
            validate_entity_type(entity_type) if entity_type is not None else None
        )
        return self._repo.list_definitions(
            tenant_context,
            entity_type=normalized_entity,
            include_archived=include_archived,
        )

    def get_definition(
        self,
        tenant_context: TenantContext,
        *,
        definition_id: str,
    ) -> CustomFieldDefinitionModel:
        self._require_permission(tenant_context, Permission.CRM_FIELDS_READ)
        definition = self._repo.get_definition_by_id(tenant_context, definition_id)
        if definition is None:
            raise ResourceNotFoundError("Custom field definition not found.")
        return definition

    def update_definition(
        self,
        tenant_context: TenantContext,
        *,
        actor_user_id: str,
        correlation_id: str,
        definition_id: str,
        label: Optional[str] = None,
        is_required: Optional[bool] = None,
        options: Optional[list[str]] = None,
    ) -> CustomFieldDefinitionModel:
        self._require_permission(tenant_context, Permission.CRM_FIELDS_MANAGE)
        definition = self._repo.get_definition_by_id(tenant_context, definition_id)
        if definition is None:
            raise ResourceNotFoundError("Custom field definition not found.")
        if definition.status != "active":
            raise ConflictError("Archived custom field definitions cannot be modified.")

        if label is not None:
            cleaned_label = label.strip()
            if not cleaned_label or len(cleaned_label) > 120:
                raise ValidationError("label must be between 1 and 120 characters.")
            definition.label = cleaned_label

        if is_required is not None:
            definition.is_required = is_required

        if options is not None:
            definition.options_json = validate_definition_options(
                definition.field_type, options
            )

        definition.updated_at = utc_now()
        self._audit.record(
            event_type="crm.custom_field.updated",
            outcome="success",
            correlation_id=correlation_id,
            organization_id=tenant_context.organization_id,
            actor_user_id=actor_user_id,
            target_type="custom_field_definition",
            target_id=definition.id,
            metadata={
                "entity_type": definition.entity_type,
                "field_key": definition.field_key,
            },
        )
        self._session.commit()
        self._session.refresh(definition)
        return definition

    def archive_definition(
        self,
        tenant_context: TenantContext,
        *,
        actor_user_id: str,
        correlation_id: str,
        definition_id: str,
    ) -> CustomFieldDefinitionModel:
        self._require_permission(tenant_context, Permission.CRM_FIELDS_MANAGE)
        definition = self._repo.get_definition_by_id(tenant_context, definition_id)
        if definition is None:
            raise ResourceNotFoundError("Custom field definition not found.")
        if definition.status == "archived":
            return definition

        definition.status = "archived"
        definition.archived_at = utc_now()
        definition.updated_at = utc_now()

        # Historical custom_field_values rows remain preserved intact.
        self._audit.record(
            event_type="crm.custom_field.archived",
            outcome="success",
            correlation_id=correlation_id,
            organization_id=tenant_context.organization_id,
            actor_user_id=actor_user_id,
            target_type="custom_field_definition",
            target_id=definition.id,
            metadata={
                "entity_type": definition.entity_type,
                "field_key": definition.field_key,
            },
        )
        self._session.commit()
        self._session.refresh(definition)
        return definition

    def apply_values_in_transaction(
        self,
        tenant_context: TenantContext,
        *,
        entity_type: str,
        record_id: str,
        custom_fields_payload: Optional[dict[str, Any]],
        is_create: bool,
    ) -> dict[str, Any]:
        """Validate and persist custom field values inside the caller's transaction."""
        normalized_entity = validate_entity_type(entity_type)
        self._resolve_target_attr(normalized_entity)

        all_defs = self._repo.list_definitions(
            tenant_context,
            entity_type=normalized_entity,
            include_archived=True,
        )
        defs_by_key = {d.field_key: d for d in all_defs}
        active_defs = [d for d in all_defs if d.status == "active"]

        existing_rows = self._repo.list_values_for_record(
            tenant_context,
            entity_type=normalized_entity,
            record_id=record_id,
        )
        existing_by_def_id = {val.field_definition_id: val for val, _ in existing_rows}

        if custom_fields_payload is not None:
            if not isinstance(custom_fields_payload, dict):
                raise ValidationError("custom_fields must be a key/value object.")

            for key, raw_value in custom_fields_payload.items():
                definition = defs_by_key.get(key)
                if definition is None:
                    raise ValidationError(
                        f"Unknown custom field '{key}' for entity '{normalized_entity}'."
                    )
                if definition.status != "active":
                    raise ValidationError(
                        f"Custom field '{key}' is archived and cannot be assigned or modified."
                    )

                normalized_value = normalize_and_validate_custom_field_value(
                    field_key=definition.field_key,
                    field_type=definition.field_type,
                    options=definition.options_json,
                    raw_value=raw_value,
                )
                if normalized_value is None:
                    if definition.is_required:
                        raise ValidationError(
                            f"Required custom field '{definition.field_key}' cannot be empty."
                        )
                    self._repo.delete_value(
                        tenant_context,
                        entity_type=normalized_entity,
                        record_id=record_id,
                        field_definition_id=definition.id,
                    )
                    existing_by_def_id.pop(definition.id, None)
                else:
                    row = self._repo.upsert_value(
                        tenant_context,
                        entity_type=normalized_entity,
                        record_id=record_id,
                        field_definition_id=definition.id,
                        normalized=normalized_value,
                    )
                    existing_by_def_id[definition.id] = row

        # On record creation, or when custom_fields was provided on update,
        # ensure every active required field has a persisted value.
        if is_create or custom_fields_payload is not None:
            missing_required = [
                d.field_key
                for d in active_defs
                if d.is_required and d.id not in existing_by_def_id
            ]
            if missing_required:
                raise ValidationError(
                    "Missing required custom fields: " + ", ".join(sorted(missing_required)),
                    details={"missing_fields": sorted(missing_required)},
                )

        self._session.flush()
        return self.load_values_map(
            tenant_context, entity_type=normalized_entity, record_id=record_id
        )

    def load_values_map(
        self,
        tenant_context: TenantContext,
        *,
        entity_type: str,
        record_id: str,
    ) -> dict[str, Any]:
        """Return serialized custom fields for one record, retaining archived field history."""
        normalized_entity = validate_entity_type(entity_type)
        self._resolve_target_attr(normalized_entity)
        rows = self._repo.list_values_for_record(
            tenant_context, entity_type=normalized_entity, record_id=record_id
        )
        return {
            definition.field_key: extract_custom_field_output_value(
                field_type=definition.field_type,
                value_text=value.value_text,
                value_integer=value.value_integer,
                value_decimal=value.value_decimal,
                currency_code=value.currency_code,
                value_boolean=value.value_boolean,
                value_date=value.value_date,
                value_json=value.value_json,
            )
            for value, definition in rows
        }

    def load_values_map_bulk(
        self,
        tenant_context: TenantContext,
        *,
        entity_type: str,
        record_ids: list[str],
    ) -> dict[str, dict[str, Any]]:
        """Batch-load serialized custom fields keyed by record_id."""
        normalized_entity = validate_entity_type(entity_type)
        target_attr = self._resolve_target_attr(normalized_entity)
        result: dict[str, dict[str, Any]] = {rid: {} for rid in record_ids}
        if not record_ids:
            return result
        rows = self._repo.list_values_for_records(
            tenant_context, entity_type=normalized_entity, record_ids=record_ids
        )
        for value, definition in rows:
            target_id = getattr(value, target_attr)
            if target_id is None:
                continue
            result.setdefault(target_id, {})[
                definition.field_key
            ] = extract_custom_field_output_value(
                field_type=definition.field_type,
                value_text=value.value_text,
                value_integer=value.value_integer,
                value_decimal=value.value_decimal,
                currency_code=value.currency_code,
                value_boolean=value.value_boolean,
                value_date=value.value_date,
                value_json=value.value_json,
            )
        return result
