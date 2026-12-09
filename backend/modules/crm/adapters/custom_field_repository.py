"""Tenant-scoped SQLAlchemy repository for custom field definitions and values."""

from __future__ import annotations

from typing import Optional

from sqlalchemy import Select, and_, select
from sqlalchemy.orm import Session

from backend.modules.crm.adapters.models import (
    CustomFieldDefinitionModel,
    CustomFieldValueModel,
)
from backend.modules.crm.domain.custom_fields import NormalizedCustomFieldValue
from backend.platform.context import TenantContext
from backend.platform.errors import ValidationError
from backend.platform.persistence.database import utc_now
from backend.platform.persistence.tenant_guard import TenantScopedRepository


class SqlAlchemyCustomFieldRepository(TenantScopedRepository):
    """Repository enforcing strict tenant scoping on custom field definitions and values."""

    _TARGET_COLUMN_BY_ENTITY = {
        "account": CustomFieldValueModel.account_id,
        "contact": CustomFieldValueModel.contact_id,
        "lead": CustomFieldValueModel.lead_id,
        "opportunity": CustomFieldValueModel.opportunity_id,
    }

    def __init__(self, session: Session) -> None:
        self._session = session

    def create_definition(
        self,
        tenant_context: TenantContext,
        *,
        entity_type: str,
        field_key: str,
        label: str,
        field_type: str,
        is_required: bool,
        options_json: Optional[list[str]],
    ) -> CustomFieldDefinitionModel:
        org_id = self.require_organization_id(tenant_context)
        definition = CustomFieldDefinitionModel(
            organization_id=org_id,
            entity_type=entity_type,
            field_key=field_key,
            label=label,
            field_type=field_type,
            is_required=is_required,
            options_json=options_json,
            status="active",
        )
        self._session.add(definition)
        return definition

    def get_definition_by_id(
        self,
        tenant_context: TenantContext,
        definition_id: str,
    ) -> Optional[CustomFieldDefinitionModel]:
        org_id = self.require_organization_id(tenant_context)
        stmt = select(CustomFieldDefinitionModel).where(
            CustomFieldDefinitionModel.organization_id == org_id,
            CustomFieldDefinitionModel.id == definition_id,
        )
        return self._session.scalar(stmt)

    def get_definition_by_key(
        self,
        tenant_context: TenantContext,
        *,
        entity_type: str,
        field_key: str,
    ) -> Optional[CustomFieldDefinitionModel]:
        org_id = self.require_organization_id(tenant_context)
        stmt = select(CustomFieldDefinitionModel).where(
            CustomFieldDefinitionModel.organization_id == org_id,
            CustomFieldDefinitionModel.entity_type == entity_type,
            CustomFieldDefinitionModel.field_key == field_key,
        )
        return self._session.scalar(stmt)

    def list_definitions(
        self,
        tenant_context: TenantContext,
        *,
        entity_type: Optional[str] = None,
        include_archived: bool = False,
    ) -> list[CustomFieldDefinitionModel]:
        org_id = self.require_organization_id(tenant_context)
        conditions = [CustomFieldDefinitionModel.organization_id == org_id]
        if entity_type is not None:
            conditions.append(CustomFieldDefinitionModel.entity_type == entity_type)
        if not include_archived:
            conditions.append(CustomFieldDefinitionModel.status == "active")
        stmt: Select[tuple[CustomFieldDefinitionModel]] = (
            select(CustomFieldDefinitionModel)
            .where(and_(*conditions))
            .order_by(
                CustomFieldDefinitionModel.entity_type.asc(),
                CustomFieldDefinitionModel.created_at.asc(),
            )
        )
        return list(self._session.scalars(stmt).all())

    def _target_column(self, entity_type: str):
        column = self._TARGET_COLUMN_BY_ENTITY.get(entity_type)
        if column is None:
            supported = ", ".join(sorted(self._TARGET_COLUMN_BY_ENTITY))
            raise ValidationError(
                f"Custom-field value storage is not yet supported for entity_type '{entity_type}'. "
                f"Currently supported value targets: {supported}."
            )
        return column

    def list_values_for_record(
        self,
        tenant_context: TenantContext,
        *,
        entity_type: str,
        record_id: str,
    ) -> list[tuple[CustomFieldValueModel, CustomFieldDefinitionModel]]:
        org_id = self.require_organization_id(tenant_context)
        target_col = self._target_column(entity_type)
        stmt = (
            select(CustomFieldValueModel, CustomFieldDefinitionModel)
            .join(
                CustomFieldDefinitionModel,
                and_(
                    CustomFieldDefinitionModel.organization_id
                    == CustomFieldValueModel.organization_id,
                    CustomFieldDefinitionModel.entity_type
                    == CustomFieldValueModel.entity_type,
                    CustomFieldDefinitionModel.id
                    == CustomFieldValueModel.field_definition_id,
                ),
            )
            .where(
                CustomFieldValueModel.organization_id == org_id,
                CustomFieldValueModel.entity_type == entity_type,
                target_col == record_id,
            )
            .order_by(CustomFieldDefinitionModel.created_at.asc())
        )
        return list(self._session.execute(stmt).all())

    def list_values_for_records(
        self,
        tenant_context: TenantContext,
        *,
        entity_type: str,
        record_ids: list[str],
    ) -> list[tuple[CustomFieldValueModel, CustomFieldDefinitionModel]]:
        org_id = self.require_organization_id(tenant_context)
        if not record_ids:
            return []
        target_col = self._target_column(entity_type)
        stmt = (
            select(CustomFieldValueModel, CustomFieldDefinitionModel)
            .join(
                CustomFieldDefinitionModel,
                and_(
                    CustomFieldDefinitionModel.organization_id
                    == CustomFieldValueModel.organization_id,
                    CustomFieldDefinitionModel.entity_type
                    == CustomFieldValueModel.entity_type,
                    CustomFieldDefinitionModel.id
                    == CustomFieldValueModel.field_definition_id,
                ),
            )
            .where(
                CustomFieldValueModel.organization_id == org_id,
                CustomFieldValueModel.entity_type == entity_type,
                target_col.in_(record_ids),
            )
            .order_by(CustomFieldDefinitionModel.created_at.asc())
        )
        return list(self._session.execute(stmt).all())

    def get_value_by_definition(
        self,
        tenant_context: TenantContext,
        *,
        entity_type: str,
        record_id: str,
        field_definition_id: str,
    ) -> Optional[CustomFieldValueModel]:
        org_id = self.require_organization_id(tenant_context)
        target_col = self._target_column(entity_type)
        stmt = select(CustomFieldValueModel).where(
            CustomFieldValueModel.organization_id == org_id,
            CustomFieldValueModel.entity_type == entity_type,
            CustomFieldValueModel.field_definition_id == field_definition_id,
            target_col == record_id,
        )
        return self._session.scalar(stmt)

    def upsert_value(
        self,
        tenant_context: TenantContext,
        *,
        entity_type: str,
        record_id: str,
        field_definition_id: str,
        normalized: NormalizedCustomFieldValue,
    ) -> CustomFieldValueModel:
        org_id = self.require_organization_id(tenant_context)
        existing = self.get_value_by_definition(
            tenant_context,
            entity_type=entity_type,
            record_id=record_id,
            field_definition_id=field_definition_id,
        )
        if existing is None:
            existing = CustomFieldValueModel(
                organization_id=org_id,
                field_definition_id=field_definition_id,
                entity_type=entity_type,
                account_id=record_id if entity_type == "account" else None,
                contact_id=record_id if entity_type == "contact" else None,
                lead_id=record_id if entity_type == "lead" else None,
                opportunity_id=record_id if entity_type == "opportunity" else None,
            )
            self._session.add(existing)

        existing.value_text = normalized.value_text
        existing.value_integer = normalized.value_integer
        existing.value_decimal = normalized.value_decimal
        existing.currency_code = normalized.currency_code
        existing.value_boolean = normalized.value_boolean
        existing.value_date = normalized.value_date
        existing.value_json = normalized.value_json
        existing.updated_at = utc_now()
        return existing

    def delete_value(
        self,
        tenant_context: TenantContext,
        *,
        entity_type: str,
        record_id: str,
        field_definition_id: str,
    ) -> None:
        existing = self.get_value_by_definition(
            tenant_context,
            entity_type=entity_type,
            record_id=record_id,
            field_definition_id=field_definition_id,
        )
        if existing is not None:
            self._session.delete(existing)
