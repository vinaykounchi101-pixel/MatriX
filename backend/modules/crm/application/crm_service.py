"""Application service for tenant-scoped Accounts, Contacts, and Account-Contacts."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Any, Optional

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.modules.audit.adapters.audit_repository import SqlAlchemyAuditRepository
from backend.modules.crm.adapters.crm_repository import SqlAlchemyCrmRepository
from backend.modules.crm.adapters.models import (
    AccountContactModel,
    AccountModel,
    ContactModel,
)
from backend.modules.crm.application.custom_field_service import CustomFieldService
from backend.modules.crm.application.duplicate_rule_service import DuplicateRuleService
from backend.modules.crm.domain.validators import (
    ALLOWED_ENTITY_TYPES,
    normalize_account_name,
    normalize_optional_email,
    normalize_optional_phone,
    normalize_optional_website,
    normalize_phone_for_dedup,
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

_ALLOWED_ENTITY_TYPES = ALLOWED_ENTITY_TYPES
_UNSET = object()


@dataclass(frozen=True)
class AccountWithCustomFields:
    account: AccountModel
    custom_fields: dict[str, Any]


@dataclass(frozen=True)
class ContactWithCustomFields:
    contact: ContactModel
    custom_fields: dict[str, Any]


class CrmService:
    """Coordinates tenant-scoped CRM Account, Contact, and relationship operations."""

    def __init__(self, session: Session) -> None:
        self._session = session
        self._crm = SqlAlchemyCrmRepository(session)
        self._orgs = SqlAlchemyOrganizationRepository(session)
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

    @staticmethod
    def _require_account_contact_read_scope(tenant_context: TenantContext) -> None:
        """Fail closed for team-scoped read-only roles (e.g. Supervisor) on Accounts/Contacts.

        Accounts and Contacts do not have an assigned_team_id column, so roles lacking
        both organization-wide read scope (crm.scope.org) and operational write access
        (crm.records.write) must be denied rather than receiving organization-wide reads.
        """
        if tenant_context.has_permission(Permission.CRM_SCOPE_ORG.value):
            return
        if tenant_context.has_permission(Permission.CRM_WRITE.value):
            return
        raise PermissionDeniedError(
            "Accounts, contacts, and account-contact relationships require organization-wide read scope.",
            details={"permission": Permission.CRM_SCOPE_ORG.value},
        )

    @staticmethod
    def _normalize_optional_email(raw: Optional[str]) -> Optional[str]:
        return normalize_optional_email(raw)

    @staticmethod
    def _normalize_optional_phone(raw: Optional[str]) -> Optional[str]:
        return normalize_optional_phone(raw)

    @staticmethod
    def _normalize_optional_website(raw: Optional[str]) -> Optional[str]:
        return normalize_optional_website(raw)

    def _validate_owner_membership(
        self,
        tenant_context: TenantContext,
        owner_membership_id: Optional[str],
    ) -> Optional[str]:
        if owner_membership_id is None:
            return None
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

    # ---- Accounts ----

    def create_account(
        self,
        tenant_context: TenantContext,
        *,
        actor_user_id: str,
        correlation_id: str,
        name: str,
        account_type: str = "customer",
        entity_type: str = "organization",
        industry: Optional[str] = None,
        website: Optional[str] = None,
        email: Optional[str] = None,
        phone: Optional[str] = None,
        description: Optional[str] = None,
        billing_address: Optional[dict[str, Any]] = None,
        shipping_address: Optional[dict[str, Any]] = None,
        owner_membership_id: Any = _UNSET,
        custom_fields: Optional[dict[str, Any]] = None,
    ) -> AccountWithCustomFields:
        self._require_permission(tenant_context, Permission.CRM_WRITE)

        cleaned_name = name.strip()
        if not cleaned_name or len(cleaned_name) > 200:
            raise ValidationError("Account name must be between 1 and 200 characters.")

        cleaned_type = account_type.strip().lower()
        if not cleaned_type or len(cleaned_type) > 64:
            raise ValidationError("account_type must be between 1 and 64 characters.")

        normalized_entity_type = entity_type.strip().lower()
        if normalized_entity_type not in _ALLOWED_ENTITY_TYPES:
            raise ValidationError("entity_type must be 'person' or 'organization'.")

        normalized_name = normalize_account_name(cleaned_name)
        self._orgs.lock_organization_for_update(tenant_context)
        enabled_rules = self._duplicate_rules.get_enabled_fields_for_entity(
            tenant_context, entity_type="account"
        )
        if "name" in enabled_rules:
            if (
                self._crm.get_active_account_by_normalized_name(
                    tenant_context, normalized_name
                )
                is not None
            ):
                raise ConflictError(
                    "An active account with this normalized name already exists in this organization.",
                    code="DUPLICATE_RECORD",
                    details={"entity_type": "account", "match_field": "name"},
                )

        resolved_owner = (
            tenant_context.membership_id
            if owner_membership_id is _UNSET
            else owner_membership_id
        )
        validated_owner = self._validate_owner_membership(tenant_context, resolved_owner)

        account = self._crm.create_account(
            tenant_context,
            name=cleaned_name,
            normalized_name=normalized_name,
            account_type=cleaned_type,
            entity_type=normalized_entity_type,
            industry=industry.strip() if industry and industry.strip() else None,
            website=self._normalize_optional_website(website),
            email=self._normalize_optional_email(email),
            phone=self._normalize_optional_phone(phone),
            description=description.strip() if description and description.strip() else None,
            billing_address=billing_address,
            shipping_address=shipping_address,
            owner_membership_id=validated_owner,
            created_by_user_id=actor_user_id,
        )
        self._session.flush()

        cf_map = self._custom_fields.apply_values_in_transaction(
            tenant_context,
            entity_type="account",
            record_id=account.id,
            custom_fields_payload=custom_fields,
            is_create=True,
        )

        self._audit.record(
            event_type="crm.account.created",
            outcome="success",
            correlation_id=correlation_id,
            organization_id=tenant_context.organization_id,
            actor_user_id=actor_user_id,
            target_type="account",
            target_id=account.id,
            metadata={
                "name": account.name,
                "entity_type": account.entity_type,
                "owner_membership_id": account.owner_membership_id,
            },
        )
        self._session.commit()
        self._session.refresh(account)
        return AccountWithCustomFields(account=account, custom_fields=cf_map)

    def list_accounts(
        self,
        tenant_context: TenantContext,
        *,
        status: Optional[str] = "active",
        search: Optional[str] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[AccountWithCustomFields], int]:
        self._require_permission(tenant_context, Permission.CRM_READ)
        self._require_account_contact_read_scope(tenant_context)
        accounts, total = self._crm.list_accounts(
            tenant_context,
            status=status,
            search=search,
            limit=limit,
            offset=offset,
        )
        cf_bulk = self._custom_fields.load_values_map_bulk(
            tenant_context,
            entity_type="account",
            record_ids=[a.id for a in accounts],
        )
        return (
            [
                AccountWithCustomFields(
                    account=acc, custom_fields=cf_bulk.get(acc.id, {})
                )
                for acc in accounts
            ],
            total,
        )

    def get_account(
        self,
        tenant_context: TenantContext,
        *,
        account_id: str,
    ) -> AccountWithCustomFields:
        self._require_permission(tenant_context, Permission.CRM_READ)
        self._require_account_contact_read_scope(tenant_context)
        account = self._crm.get_account_by_id(tenant_context, account_id)
        if account is None:
            raise ResourceNotFoundError("Account not found.")
        cf_map = self._custom_fields.load_values_map(
            tenant_context, entity_type="account", record_id=account.id
        )
        return AccountWithCustomFields(account=account, custom_fields=cf_map)

    def update_account(
        self,
        tenant_context: TenantContext,
        *,
        actor_user_id: str,
        correlation_id: str,
        account_id: str,
        fields_set: set[str],
        name: Optional[str] = None,
        account_type: Optional[str] = None,
        entity_type: Optional[str] = None,
        industry: Optional[str] = None,
        website: Optional[str] = None,
        email: Optional[str] = None,
        phone: Optional[str] = None,
        description: Optional[str] = None,
        billing_address: Optional[dict[str, Any]] = None,
        shipping_address: Optional[dict[str, Any]] = None,
        owner_membership_id: Optional[str] = None,
        custom_fields: Optional[dict[str, Any]] = None,
    ) -> AccountWithCustomFields:
        self._require_permission(tenant_context, Permission.CRM_WRITE)
        if "name" in fields_set:
            self._orgs.lock_organization_for_update(tenant_context)
        account = self._crm.get_account_by_id(tenant_context, account_id)
        if account is None:
            raise ResourceNotFoundError("Account not found.")
        if account.status != "active":
            raise ConflictError("Archived accounts cannot be edited.")

        previous_normalized_name = account.normalized_name or normalize_account_name(account.name)
        if "name" in fields_set:
            if not name or not name.strip() or len(name.strip()) > 200:
                raise ValidationError("Account name must be between 1 and 200 characters.")
            cleaned_name = name.strip()
            new_normalized_name = normalize_account_name(cleaned_name)
            if new_normalized_name != previous_normalized_name:
                enabled_rules = self._duplicate_rules.get_enabled_fields_for_entity(
                    tenant_context, entity_type="account"
                )
                if "name" in enabled_rules:
                    if (
                        self._crm.get_active_account_by_normalized_name(
                            tenant_context,
                            new_normalized_name,
                            exclude_id=account.id,
                        )
                        is not None
                    ):
                        raise ConflictError(
                            "An active account with this normalized name already exists in this organization.",
                            code="DUPLICATE_RECORD",
                            details={"entity_type": "account", "match_field": "name"},
                        )
            account.name = cleaned_name
            account.normalized_name = new_normalized_name
        elif not account.normalized_name:
            account.normalized_name = previous_normalized_name
        if "account_type" in fields_set:
            if not account_type or not account_type.strip() or len(account_type.strip()) > 64:
                raise ValidationError("account_type must be between 1 and 64 characters.")
            account.account_type = account_type.strip().lower()
        if "entity_type" in fields_set:
            if not entity_type or entity_type.strip().lower() not in _ALLOWED_ENTITY_TYPES:
                raise ValidationError("entity_type must be 'person' or 'organization'.")
            account.entity_type = entity_type.strip().lower()
        if "industry" in fields_set:
            account.industry = industry.strip() if industry and industry.strip() else None
        if "website" in fields_set:
            account.website = self._normalize_optional_website(website)
        if "email" in fields_set:
            account.email = self._normalize_optional_email(email)
        if "phone" in fields_set:
            account.phone = self._normalize_optional_phone(phone)
        if "description" in fields_set:
            account.description = (
                description.strip() if description and description.strip() else None
            )
        if "billing_address" in fields_set:
            account.billing_address = billing_address
        if "shipping_address" in fields_set:
            account.shipping_address = shipping_address
        previous_owner_membership_id = account.owner_membership_id
        if "owner_membership_id" in fields_set:
            account.owner_membership_id = self._validate_owner_membership(
                tenant_context, owner_membership_id
            )

        account.updated_at = utc_now()
        cf_map = self._custom_fields.apply_values_in_transaction(
            tenant_context,
            entity_type="account",
            record_id=account.id,
            custom_fields_payload=custom_fields if "custom_fields" in fields_set else None,
            is_create=False,
        )

        audit_metadata: dict[str, Any] = {"updated_fields": sorted(fields_set)}
        if "owner_membership_id" in fields_set:
            audit_metadata["previous_owner_membership_id"] = previous_owner_membership_id
            audit_metadata["new_owner_membership_id"] = account.owner_membership_id

        self._audit.record(
            event_type="crm.account.updated",
            outcome="success",
            correlation_id=correlation_id,
            organization_id=tenant_context.organization_id,
            actor_user_id=actor_user_id,
            target_type="account",
            target_id=account.id,
            metadata=audit_metadata,
        )
        self._session.commit()
        self._session.refresh(account)
        return AccountWithCustomFields(account=account, custom_fields=cf_map)

    def archive_account(
        self,
        tenant_context: TenantContext,
        *,
        actor_user_id: str,
        correlation_id: str,
        account_id: str,
    ) -> AccountWithCustomFields:
        self._require_permission(tenant_context, Permission.CRM_ARCHIVE)
        account = self._crm.get_account_by_id(tenant_context, account_id)
        if account is None:
            raise ResourceNotFoundError("Account not found.")

        if account.status != "archived":
            now = utc_now()
            account.status = "archived"
            account.archived_at = now
            account.updated_at = now
            # Relationship history and custom field values remain preserved intact.
            self._audit.record(
                event_type="crm.account.archived",
                outcome="success",
                correlation_id=correlation_id,
                organization_id=tenant_context.organization_id,
                actor_user_id=actor_user_id,
                target_type="account",
                target_id=account.id,
                metadata={"name": account.name},
            )
            self._session.commit()
            self._session.refresh(account)

        cf_map = self._custom_fields.load_values_map(
            tenant_context, entity_type="account", record_id=account.id
        )
        return AccountWithCustomFields(account=account, custom_fields=cf_map)

    # ---- Contacts ----

    def create_contact(
        self,
        tenant_context: TenantContext,
        *,
        actor_user_id: str,
        correlation_id: str,
        first_name: str,
        last_name: Optional[str] = None,
        display_name: Optional[str] = None,
        email: Optional[str] = None,
        phone: Optional[str] = None,
        alternate_phone: Optional[str] = None,
        description: Optional[str] = None,
        owner_membership_id: Any = _UNSET,
        custom_fields: Optional[dict[str, Any]] = None,
    ) -> ContactWithCustomFields:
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

        normalized_email = self._normalize_optional_email(email)
        normalized_phone = self._normalize_optional_phone(phone)
        dedup_phone = normalize_phone_for_dedup(normalized_phone)
        self._orgs.lock_organization_for_update(tenant_context)
        enabled_rules = self._duplicate_rules.get_enabled_fields_for_entity(
            tenant_context, entity_type="contact"
        )

        if "email" in enabled_rules and normalized_email is not None:
            existing = self._crm.get_active_contact_by_email(
                tenant_context, normalized_email
            )
            if existing is not None:
                raise ConflictError(
                    "An active contact with this email already exists in this organization.",
                    code="DUPLICATE_RECORD",
                    details={"entity_type": "contact", "match_field": "email"},
                )

        if "phone" in enabled_rules and dedup_phone is not None:
            existing_phone = self._crm.get_active_contact_by_normalized_phone(
                tenant_context, dedup_phone
            )
            if existing_phone is not None:
                raise ConflictError(
                    "An active contact with this phone number already exists in this organization.",
                    code="DUPLICATE_RECORD",
                    details={"entity_type": "contact", "match_field": "phone"},
                )

        resolved_owner = (
            tenant_context.membership_id
            if owner_membership_id is _UNSET
            else owner_membership_id
        )
        validated_owner = self._validate_owner_membership(tenant_context, resolved_owner)

        contact = self._crm.create_contact(
            tenant_context,
            first_name=cleaned_first,
            last_name=cleaned_last,
            display_name=computed_display,
            email=normalized_email,
            phone=normalized_phone,
            normalized_phone=dedup_phone,
            alternate_phone=self._normalize_optional_phone(alternate_phone),
            description=description.strip() if description and description.strip() else None,
            owner_membership_id=validated_owner,
            created_by_user_id=actor_user_id,
        )
        try:
            self._session.flush()
        except IntegrityError as exc:
            self._session.rollback()
            raise ConflictError(
                "An active contact with this email already exists in this organization.",
                code="DUPLICATE_RECORD",
                details={"entity_type": "contact", "match_field": "email"},
            ) from exc

        cf_map = self._custom_fields.apply_values_in_transaction(
            tenant_context,
            entity_type="contact",
            record_id=contact.id,
            custom_fields_payload=custom_fields,
            is_create=True,
        )

        self._audit.record(
            event_type="crm.contact.created",
            outcome="success",
            correlation_id=correlation_id,
            organization_id=tenant_context.organization_id,
            actor_user_id=actor_user_id,
            target_type="contact",
            target_id=contact.id,
            metadata={
                "display_name": contact.display_name,
                "owner_membership_id": contact.owner_membership_id,
            },
        )
        self._session.commit()
        self._session.refresh(contact)
        return ContactWithCustomFields(contact=contact, custom_fields=cf_map)

    def list_contacts(
        self,
        tenant_context: TenantContext,
        *,
        status: Optional[str] = "active",
        search: Optional[str] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[ContactWithCustomFields], int]:
        self._require_permission(tenant_context, Permission.CRM_READ)
        self._require_account_contact_read_scope(tenant_context)
        contacts, total = self._crm.list_contacts(
            tenant_context,
            status=status,
            search=search,
            limit=limit,
            offset=offset,
        )
        cf_bulk = self._custom_fields.load_values_map_bulk(
            tenant_context,
            entity_type="contact",
            record_ids=[c.id for c in contacts],
        )
        return (
            [
                ContactWithCustomFields(
                    contact=c, custom_fields=cf_bulk.get(c.id, {})
                )
                for c in contacts
            ],
            total,
        )

    def get_contact(
        self,
        tenant_context: TenantContext,
        *,
        contact_id: str,
    ) -> ContactWithCustomFields:
        self._require_permission(tenant_context, Permission.CRM_READ)
        self._require_account_contact_read_scope(tenant_context)
        contact = self._crm.get_contact_by_id(tenant_context, contact_id)
        if contact is None:
            raise ResourceNotFoundError("Contact not found.")
        cf_map = self._custom_fields.load_values_map(
            tenant_context, entity_type="contact", record_id=contact.id
        )
        return ContactWithCustomFields(contact=contact, custom_fields=cf_map)

    def update_contact(
        self,
        tenant_context: TenantContext,
        *,
        actor_user_id: str,
        correlation_id: str,
        contact_id: str,
        fields_set: set[str],
        first_name: Optional[str] = None,
        last_name: Optional[str] = None,
        display_name: Optional[str] = None,
        email: Optional[str] = None,
        phone: Optional[str] = None,
        alternate_phone: Optional[str] = None,
        description: Optional[str] = None,
        owner_membership_id: Optional[str] = None,
        custom_fields: Optional[dict[str, Any]] = None,
    ) -> ContactWithCustomFields:
        self._require_permission(tenant_context, Permission.CRM_WRITE)
        if "email" in fields_set or "phone" in fields_set:
            self._orgs.lock_organization_for_update(tenant_context)
        contact = self._crm.get_contact_by_id(tenant_context, contact_id)
        if contact is None:
            raise ResourceNotFoundError("Contact not found.")
        if contact.status != "active":
            raise ConflictError("Archived contacts cannot be edited.")

        if "first_name" in fields_set:
            if not first_name or not first_name.strip() or len(first_name.strip()) > 120:
                raise ValidationError("first_name must be between 1 and 120 characters.")
            contact.first_name = first_name.strip()
        if "last_name" in fields_set:
            contact.last_name = (
                last_name.strip() if last_name and last_name.strip() else None
            )
        if "display_name" in fields_set:
            if display_name and display_name.strip():
                if len(display_name.strip()) > 250:
                    raise ValidationError("display_name must be 250 characters or fewer.")
                contact.display_name = display_name.strip()
            else:
                contact.display_name = (
                    f"{contact.first_name} {contact.last_name or ''}".strip()
                )
        elif "first_name" in fields_set or "last_name" in fields_set:
            contact.display_name = (
                f"{contact.first_name} {contact.last_name or ''}".strip()
            )

        enabled_rules = self._duplicate_rules.get_enabled_fields_for_entity(
            tenant_context, entity_type="contact"
        )
        previous_email = contact.email
        previous_dedup_phone = contact.normalized_phone or normalize_phone_for_dedup(
            contact.phone
        )

        if "email" in fields_set:
            normalized_email = self._normalize_optional_email(email)
            if (
                "email" in enabled_rules
                and normalized_email is not None
                and normalized_email != previous_email
            ):
                existing = self._crm.get_active_contact_by_email(
                    tenant_context, normalized_email, exclude_id=contact.id
                )
                if existing is not None:
                    raise ConflictError(
                        "An active contact with this email already exists in this organization.",
                        code="DUPLICATE_RECORD",
                        details={"entity_type": "contact", "match_field": "email"},
                    )
            contact.email = normalized_email

        if "phone" in fields_set:
            normalized_phone = self._normalize_optional_phone(phone)
            new_dedup_phone = normalize_phone_for_dedup(normalized_phone)
            if (
                "phone" in enabled_rules
                and new_dedup_phone is not None
                and new_dedup_phone != previous_dedup_phone
            ):
                existing_phone = self._crm.get_active_contact_by_normalized_phone(
                    tenant_context, new_dedup_phone, exclude_id=contact.id
                )
                if existing_phone is not None:
                    raise ConflictError(
                        "An active contact with this phone number already exists in this organization.",
                        code="DUPLICATE_RECORD",
                        details={"entity_type": "contact", "match_field": "phone"},
                    )
            contact.phone = normalized_phone
            contact.normalized_phone = new_dedup_phone
        if "alternate_phone" in fields_set:
            contact.alternate_phone = self._normalize_optional_phone(alternate_phone)
        if "description" in fields_set:
            contact.description = (
                description.strip() if description and description.strip() else None
            )
        previous_owner_membership_id = contact.owner_membership_id
        if "owner_membership_id" in fields_set:
            contact.owner_membership_id = self._validate_owner_membership(
                tenant_context, owner_membership_id
            )

        contact.updated_at = utc_now()
        try:
            self._session.flush()
        except IntegrityError as exc:
            self._session.rollback()
            raise ConflictError(
                "An active contact with this email already exists in this organization.",
                code="DUPLICATE_RECORD",
                details={"entity_type": "contact", "match_field": "email"},
            ) from exc

        cf_map = self._custom_fields.apply_values_in_transaction(
            tenant_context,
            entity_type="contact",
            record_id=contact.id,
            custom_fields_payload=custom_fields if "custom_fields" in fields_set else None,
            is_create=False,
        )

        audit_metadata: dict[str, Any] = {"updated_fields": sorted(fields_set)}
        if "owner_membership_id" in fields_set:
            audit_metadata["previous_owner_membership_id"] = previous_owner_membership_id
            audit_metadata["new_owner_membership_id"] = contact.owner_membership_id

        self._audit.record(
            event_type="crm.contact.updated",
            outcome="success",
            correlation_id=correlation_id,
            organization_id=tenant_context.organization_id,
            actor_user_id=actor_user_id,
            target_type="contact",
            target_id=contact.id,
            metadata=audit_metadata,
        )
        self._session.commit()
        self._session.refresh(contact)
        return ContactWithCustomFields(contact=contact, custom_fields=cf_map)

    def archive_contact(
        self,
        tenant_context: TenantContext,
        *,
        actor_user_id: str,
        correlation_id: str,
        contact_id: str,
    ) -> ContactWithCustomFields:
        self._require_permission(tenant_context, Permission.CRM_ARCHIVE)
        contact = self._crm.get_contact_by_id(tenant_context, contact_id)
        if contact is None:
            raise ResourceNotFoundError("Contact not found.")

        if contact.status != "archived":
            now = utc_now()
            contact.status = "archived"
            contact.archived_at = now
            contact.updated_at = now
            self._audit.record(
                event_type="crm.contact.archived",
                outcome="success",
                correlation_id=correlation_id,
                organization_id=tenant_context.organization_id,
                actor_user_id=actor_user_id,
                target_type="contact",
                target_id=contact.id,
                metadata={"display_name": contact.display_name},
            )
            self._session.commit()
            self._session.refresh(contact)

        cf_map = self._custom_fields.load_values_map(
            tenant_context, entity_type="contact", record_id=contact.id
        )
        return ContactWithCustomFields(contact=contact, custom_fields=cf_map)

    # ---- Account-Contact Relationships ----

    def link_contact_to_account(
        self,
        tenant_context: TenantContext,
        *,
        actor_user_id: str,
        correlation_id: str,
        account_id: str,
        contact_id: str,
        job_title: Optional[str] = None,
        department: Optional[str] = None,
        relationship_type: str = "employee",
        is_primary: bool = False,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
    ) -> tuple[AccountContactModel, AccountModel, ContactModel]:
        self._require_permission(tenant_context, Permission.CRM_WRITE)

        account = self._crm.get_account_by_id(tenant_context, account_id)
        if account is None:
            raise ResourceNotFoundError("Account not found.")
        if account.status != "active":
            raise ConflictError("Cannot link contacts to an archived account.")

        contact = self._crm.get_contact_by_id(tenant_context, contact_id)
        if contact is None:
            raise ValidationError(
                "Contact does not exist within this organization."
            )
        if contact.status != "active":
            raise ConflictError("Cannot link an archived contact.")

        cleaned_rel_type = relationship_type.strip().lower()
        if not cleaned_rel_type or len(cleaned_rel_type) > 64:
            raise ValidationError("relationship_type must be between 1 and 64 characters.")

        if start_date is not None and end_date is not None and end_date < start_date:
            raise ValidationError("end_date cannot precede start_date.")

        if (
            self._crm.get_active_account_contact_pair(
                tenant_context, account_id=account.id, contact_id=contact.id
            )
            is not None
        ):
            raise ConflictError(
                "An active relationship already exists between this account and contact."
            )

        if is_primary:
            existing_primary = self._crm.get_active_primary_for_account(
                tenant_context, account_id=account.id
            )
            if existing_primary is not None:
                raise ConflictError(
                    "Account already has an active primary contact."
                )

        rel = self._crm.create_account_contact(
            tenant_context,
            account_id=account.id,
            contact_id=contact.id,
            job_title=job_title.strip() if job_title and job_title.strip() else None,
            department=department.strip() if department and department.strip() else None,
            relationship_type=cleaned_rel_type,
            is_primary=is_primary,
            start_date=start_date,
            end_date=end_date,
        )
        try:
            self._session.flush()
        except IntegrityError as exc:
            self._session.rollback()
            raise ConflictError(
                "Relationship violates active uniqueness or primary contact constraint."
            ) from exc

        self._audit.record(
            event_type="crm.account_contact.created",
            outcome="success",
            correlation_id=correlation_id,
            organization_id=tenant_context.organization_id,
            actor_user_id=actor_user_id,
            target_type="account_contact",
            target_id=rel.id,
            metadata={
                "account_id": account.id,
                "contact_id": contact.id,
                "relationship_type": rel.relationship_type,
                "is_primary": rel.is_primary,
            },
        )
        self._session.commit()
        self._session.refresh(rel)
        return rel, account, contact

    def list_account_contacts(
        self,
        tenant_context: TenantContext,
        *,
        account_id: str,
        include_ended: bool = False,
    ) -> list[tuple[AccountContactModel, ContactModel]]:
        self._require_permission(tenant_context, Permission.CRM_READ)
        self._require_account_contact_read_scope(tenant_context)
        account = self._crm.get_account_by_id(tenant_context, account_id)
        if account is None:
            raise ResourceNotFoundError("Account not found.")
        return self._crm.list_contacts_for_account(
            tenant_context, account_id=account_id, include_ended=include_ended
        )

    def list_contact_accounts(
        self,
        tenant_context: TenantContext,
        *,
        contact_id: str,
        include_ended: bool = False,
    ) -> list[tuple[AccountContactModel, AccountModel]]:
        self._require_permission(tenant_context, Permission.CRM_READ)
        self._require_account_contact_read_scope(tenant_context)
        contact = self._crm.get_contact_by_id(tenant_context, contact_id)
        if contact is None:
            raise ResourceNotFoundError("Contact not found.")
        return self._crm.list_accounts_for_contact(
            tenant_context, contact_id=contact_id, include_ended=include_ended
        )

    def update_account_contact(
        self,
        tenant_context: TenantContext,
        *,
        actor_user_id: str,
        correlation_id: str,
        account_id: str,
        relationship_id: str,
        fields_set: set[str],
        job_title: Optional[str] = None,
        department: Optional[str] = None,
        relationship_type: Optional[str] = None,
        is_primary: Optional[bool] = None,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
    ) -> AccountContactModel:
        self._require_permission(tenant_context, Permission.CRM_WRITE)
        rel = self._crm.get_account_contact_by_id(
            tenant_context, account_id=account_id, relationship_id=relationship_id
        )
        if rel is None:
            raise ResourceNotFoundError("Account-contact relationship not found.")
        if rel.status != "active":
            raise ConflictError("Ended relationships cannot be modified.")

        if "job_title" in fields_set:
            rel.job_title = job_title.strip() if job_title and job_title.strip() else None
        if "department" in fields_set:
            rel.department = (
                department.strip() if department and department.strip() else None
            )
        if "relationship_type" in fields_set:
            if (
                not relationship_type
                or not relationship_type.strip()
                or len(relationship_type.strip()) > 64
            ):
                raise ValidationError(
                    "relationship_type must be between 1 and 64 characters."
                )
            rel.relationship_type = relationship_type.strip().lower()
        if "start_date" in fields_set:
            rel.start_date = start_date
        if "end_date" in fields_set:
            rel.end_date = end_date
        if rel.start_date is not None and rel.end_date is not None and rel.end_date < rel.start_date:
            raise ValidationError("end_date cannot precede start_date.")

        if "is_primary" in fields_set and is_primary is not None:
            if is_primary:
                existing_primary = self._crm.get_active_primary_for_account(
                    tenant_context,
                    account_id=account_id,
                    exclude_relationship_id=rel.id,
                )
                if existing_primary is not None:
                    raise ConflictError("Account already has an active primary contact.")
            rel.is_primary = is_primary

        rel.updated_at = utc_now()
        try:
            self._session.flush()
        except IntegrityError as exc:
            self._session.rollback()
            raise ConflictError(
                "Relationship update violates active primary contact uniqueness."
            ) from exc

        self._audit.record(
            event_type="crm.account_contact.updated",
            outcome="success",
            correlation_id=correlation_id,
            organization_id=tenant_context.organization_id,
            actor_user_id=actor_user_id,
            target_type="account_contact",
            target_id=rel.id,
            metadata={"updated_fields": sorted(fields_set)},
        )
        self._session.commit()
        self._session.refresh(rel)
        return rel

    def end_account_contact(
        self,
        tenant_context: TenantContext,
        *,
        actor_user_id: str,
        correlation_id: str,
        account_id: str,
        relationship_id: str,
        end_date: Optional[date] = None,
    ) -> AccountContactModel:
        self._require_permission(tenant_context, Permission.CRM_WRITE)
        rel = self._crm.get_account_contact_by_id(
            tenant_context, account_id=account_id, relationship_id=relationship_id
        )
        if rel is None:
            raise ResourceNotFoundError("Account-contact relationship not found.")
        if rel.status == "ended":
            return rel

        resolved_end_date = end_date or utc_now().date()
        if rel.start_date is not None and resolved_end_date < rel.start_date:
            raise ValidationError("end_date cannot precede start_date.")

        rel.status = "ended"
        rel.end_date = resolved_end_date
        rel.updated_at = utc_now()

        self._audit.record(
            event_type="crm.account_contact.ended",
            outcome="success",
            correlation_id=correlation_id,
            organization_id=tenant_context.organization_id,
            actor_user_id=actor_user_id,
            target_type="account_contact",
            target_id=rel.id,
            metadata={
                "account_id": rel.account_id,
                "contact_id": rel.contact_id,
                "end_date": resolved_end_date.isoformat(),
            },
        )
        self._session.commit()
        self._session.refresh(rel)
        return rel
