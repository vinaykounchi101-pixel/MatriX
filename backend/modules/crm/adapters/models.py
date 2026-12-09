"""SQLAlchemy ORM models for CRM Accounts, Contacts, Account-Contacts, and Custom Fields."""

from datetime import date, datetime
from decimal import Decimal
from typing import Any, Optional
import uuid

from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    CheckConstraint,
    Date,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from backend.platform.persistence.database import Base, UTCDateTime, utc_now


class AccountModel(Base):
    """Tenant-scoped customer or organization Account entity."""

    __tablename__ = "accounts"
    __table_args__ = (
        UniqueConstraint("organization_id", "id", name="uq_accounts_org_id"),
        ForeignKeyConstraint(
            ["organization_id", "owner_membership_id"],
            ["organization_memberships.organization_id", "organization_memberships.id"],
            name="fk_accounts_org_owner_membership",
            ondelete="NO ACTION",
        ),
        Index("ix_accounts_org_status_name", "organization_id", "status", "name"),
        Index("ix_accounts_org_norm_name", "organization_id", "normalized_name"),
    )

    id: Mapped[str] = mapped_column(
        Uuid(as_uuid=False),
        primary_key=True,
        default=lambda: str(uuid.uuid4()),
    )
    organization_id: Mapped[str] = mapped_column(
        Uuid(as_uuid=False),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    normalized_name: Mapped[str] = mapped_column(
        String(200), nullable=False, default="", server_default=""
    )
    account_type: Mapped[str] = mapped_column(
        String(64), nullable=False, default="customer", server_default="customer"
    )
    entity_type: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="organization",
        server_default="organization",
    )
    industry: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    website: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    email: Mapped[Optional[str]] = mapped_column(String(320), nullable=True)
    phone: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    billing_address: Mapped[Optional[dict[str, Any]]] = mapped_column(JSON, nullable=True)
    shipping_address: Mapped[Optional[dict[str, Any]]] = mapped_column(JSON, nullable=True)
    owner_membership_id: Mapped[Optional[str]] = mapped_column(
        Uuid(as_uuid=False),
        index=True,
        nullable=True,
    )
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="active", server_default="active"
    )
    archived_at: Mapped[Optional[datetime]] = mapped_column(UTCDateTime(), nullable=True)
    created_by_user_id: Mapped[Optional[str]] = mapped_column(
        Uuid(as_uuid=False),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        UTCDateTime(), nullable=False, default=utc_now
    )
    updated_at: Mapped[datetime] = mapped_column(
        UTCDateTime(), nullable=False, default=utc_now, onupdate=utc_now
    )


class ContactModel(Base):
    """Tenant-scoped Contact person (email/phone are never globally unique)."""

    __tablename__ = "contacts"
    __table_args__ = (
        UniqueConstraint("organization_id", "id", name="uq_contacts_org_id"),
        ForeignKeyConstraint(
            ["organization_id", "owner_membership_id"],
            ["organization_memberships.organization_id", "organization_memberships.id"],
            name="fk_contacts_org_owner_membership",
            ondelete="NO ACTION",
        ),
        Index("ix_contacts_org_phone", "organization_id", "phone"),
        Index("ix_contacts_org_norm_phone", "organization_id", "normalized_phone"),
        Index(
            "ix_contacts_org_active_email",
            "organization_id",
            "email",
            unique=True,
            sqlite_where=text("email IS NOT NULL AND status = 'active'"),
            postgresql_where=text("email IS NOT NULL AND status = 'active'"),
        ),
    )

    id: Mapped[str] = mapped_column(
        Uuid(as_uuid=False),
        primary_key=True,
        default=lambda: str(uuid.uuid4()),
    )
    organization_id: Mapped[str] = mapped_column(
        Uuid(as_uuid=False),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    first_name: Mapped[str] = mapped_column(String(120), nullable=False)
    last_name: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    display_name: Mapped[str] = mapped_column(String(250), nullable=False)
    email: Mapped[Optional[str]] = mapped_column(String(320), nullable=True)
    phone: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    normalized_phone: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    alternate_phone: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    owner_membership_id: Mapped[Optional[str]] = mapped_column(
        Uuid(as_uuid=False),
        index=True,
        nullable=True,
    )
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="active", server_default="active"
    )
    archived_at: Mapped[Optional[datetime]] = mapped_column(UTCDateTime(), nullable=True)
    created_by_user_id: Mapped[Optional[str]] = mapped_column(
        Uuid(as_uuid=False),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        UTCDateTime(), nullable=False, default=utc_now
    )
    updated_at: Mapped[datetime] = mapped_column(
        UTCDateTime(), nullable=False, default=utc_now, onupdate=utc_now
    )


class AccountContactModel(Base):
    """Many-to-many Account-Contact link retaining job role, primary flag, and history."""

    __tablename__ = "account_contacts"
    __table_args__ = (
        ForeignKeyConstraint(
            ["organization_id", "account_id"],
            ["accounts.organization_id", "accounts.id"],
            name="fk_account_contacts_org_account",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["organization_id", "contact_id"],
            ["contacts.organization_id", "contacts.id"],
            name="fk_account_contacts_org_contact",
            ondelete="CASCADE",
        ),
        Index(
            "ix_account_contacts_active_pair",
            "organization_id",
            "account_id",
            "contact_id",
            unique=True,
            sqlite_where=text("status = 'active'"),
            postgresql_where=text("status = 'active'"),
        ),
        Index(
            "ix_account_contacts_active_primary",
            "organization_id",
            "account_id",
            unique=True,
            sqlite_where=text("status = 'active' AND is_primary = 1"),
            postgresql_where=text("status = 'active' AND is_primary IS TRUE"),
        ),
    )

    id: Mapped[str] = mapped_column(
        Uuid(as_uuid=False),
        primary_key=True,
        default=lambda: str(uuid.uuid4()),
    )
    organization_id: Mapped[str] = mapped_column(
        Uuid(as_uuid=False),
        index=True,
        nullable=False,
    )
    account_id: Mapped[str] = mapped_column(
        Uuid(as_uuid=False),
        index=True,
        nullable=False,
    )
    contact_id: Mapped[str] = mapped_column(
        Uuid(as_uuid=False),
        index=True,
        nullable=False,
    )
    job_title: Mapped[Optional[str]] = mapped_column(String(150), nullable=True)
    department: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    relationship_type: Mapped[str] = mapped_column(
        String(64), nullable=False, default="employee", server_default="employee"
    )
    is_primary: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )
    start_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    end_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="active", server_default="active"
    )
    created_at: Mapped[datetime] = mapped_column(
        UTCDateTime(), nullable=False, default=utc_now
    )
    updated_at: Mapped[datetime] = mapped_column(
        UTCDateTime(), nullable=False, default=utc_now, onupdate=utc_now
    )


class LeadModel(Base):
    """Tenant-scoped CRM Lead (strictly separate from Opportunity/Pipeline entities)."""

    __tablename__ = "leads"
    __table_args__ = (
        UniqueConstraint("organization_id", "id", name="uq_leads_org_id"),
        ForeignKeyConstraint(
            ["organization_id", "owner_membership_id"],
            ["organization_memberships.organization_id", "organization_memberships.id"],
            name="fk_leads_org_owner_membership",
            ondelete="NO ACTION",
        ),
        ForeignKeyConstraint(
            ["organization_id", "assigned_team_id"],
            ["teams.organization_id", "teams.id"],
            name="fk_leads_org_assigned_team",
            ondelete="NO ACTION",
        ),
        Index("ix_leads_org_status_created", "organization_id", "status", "created_at"),
        Index("ix_leads_org_owner", "organization_id", "owner_membership_id"),
        Index("ix_leads_org_team", "organization_id", "assigned_team_id"),
        Index("ix_leads_org_lead_status", "organization_id", "lead_status"),
        Index("ix_leads_org_norm_phone", "organization_id", "normalized_phone"),
        Index(
            "ix_leads_org_active_email",
            "organization_id",
            "email",
            unique=True,
            sqlite_where=text("email IS NOT NULL AND status = 'active'"),
            postgresql_where=text("email IS NOT NULL AND status = 'active'"),
        ),
    )

    id: Mapped[str] = mapped_column(
        Uuid(as_uuid=False),
        primary_key=True,
        default=lambda: str(uuid.uuid4()),
    )
    organization_id: Mapped[str] = mapped_column(
        Uuid(as_uuid=False),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    first_name: Mapped[str] = mapped_column(String(120), nullable=False)
    last_name: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    display_name: Mapped[str] = mapped_column(String(250), nullable=False)
    company_name: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    email: Mapped[Optional[str]] = mapped_column(String(320), nullable=True)
    phone: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    normalized_phone: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    alternate_phone: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    website: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    industry: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    source: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    lead_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="new", server_default="new"
    )
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    owner_membership_id: Mapped[Optional[str]] = mapped_column(
        Uuid(as_uuid=False),
        index=True,
        nullable=True,
    )
    assigned_team_id: Mapped[Optional[str]] = mapped_column(
        Uuid(as_uuid=False),
        index=True,
        nullable=True,
    )
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="active", server_default="active"
    )
    archived_at: Mapped[Optional[datetime]] = mapped_column(UTCDateTime(), nullable=True)
    created_by_user_id: Mapped[Optional[str]] = mapped_column(
        Uuid(as_uuid=False),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        UTCDateTime(), nullable=False, default=utc_now
    )
    updated_at: Mapped[datetime] = mapped_column(
        UTCDateTime(), nullable=False, default=utc_now, onupdate=utc_now
    )


class CustomFieldDefinitionModel(Base):
    """Tenant-scoped typed custom field definition for CRM entities."""

    __tablename__ = "custom_field_definitions"
    __table_args__ = (
        UniqueConstraint("organization_id", "id", name="uq_custom_field_defs_org_id"),
        UniqueConstraint(
            "organization_id",
            "entity_type",
            "id",
            name="uq_custom_field_defs_org_entity_id",
        ),
        UniqueConstraint(
            "organization_id",
            "entity_type",
            "field_key",
            name="uq_custom_field_defs_org_entity_key",
        ),
    )

    id: Mapped[str] = mapped_column(
        Uuid(as_uuid=False),
        primary_key=True,
        default=lambda: str(uuid.uuid4()),
    )
    organization_id: Mapped[str] = mapped_column(
        Uuid(as_uuid=False),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    entity_type: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    field_key: Mapped[str] = mapped_column(String(64), nullable=False)
    label: Mapped[str] = mapped_column(String(120), nullable=False)
    field_type: Mapped[str] = mapped_column(String(32), nullable=False)
    is_required: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )
    options_json: Mapped[Optional[list[str]]] = mapped_column(JSON, nullable=True)
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="active", server_default="active"
    )
    archived_at: Mapped[Optional[datetime]] = mapped_column(UTCDateTime(), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        UTCDateTime(), nullable=False, default=utc_now
    )
    updated_at: Mapped[datetime] = mapped_column(
        UTCDateTime(), nullable=False, default=utc_now, onupdate=utc_now
    )


class CustomFieldValueModel(Base):
    """Typed custom-field values with FK-enforced same-tenant, same-entity targets."""

    __tablename__ = "custom_field_values"
    __table_args__ = (
        ForeignKeyConstraint(
            ["organization_id", "entity_type", "field_definition_id"],
            [
                "custom_field_definitions.organization_id",
                "custom_field_definitions.entity_type",
                "custom_field_definitions.id",
            ],
            name="fk_cfv_org_entity_def",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["organization_id", "account_id"],
            ["accounts.organization_id", "accounts.id"],
            name="fk_cfv_org_account",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["organization_id", "contact_id"],
            ["contacts.organization_id", "contacts.id"],
            name="fk_cfv_org_contact",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["organization_id", "lead_id"],
            ["leads.organization_id", "leads.id"],
            name="fk_cfv_org_lead",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["organization_id", "opportunity_id"],
            ["opportunities.organization_id", "opportunities.id"],
            name="fk_cfv_org_opportunity",
            ondelete="CASCADE",
        ),
        CheckConstraint(
            "(entity_type = 'account' AND account_id IS NOT NULL AND contact_id IS NULL AND lead_id IS NULL AND opportunity_id IS NULL) OR "
            "(entity_type = 'contact' AND contact_id IS NOT NULL AND account_id IS NULL AND lead_id IS NULL AND opportunity_id IS NULL) OR "
            "(entity_type = 'lead' AND lead_id IS NOT NULL AND account_id IS NULL AND contact_id IS NULL AND opportunity_id IS NULL) OR "
            "(entity_type = 'opportunity' AND opportunity_id IS NOT NULL AND account_id IS NULL AND contact_id IS NULL AND lead_id IS NULL)",
            name="ck_cfv_exactly_one_target",
        ),
        Index(
            "ix_cfv_unique_account",
            "organization_id",
            "field_definition_id",
            "account_id",
            unique=True,
            sqlite_where=text("account_id IS NOT NULL"),
            postgresql_where=text("account_id IS NOT NULL"),
        ),
        Index(
            "ix_cfv_unique_contact",
            "organization_id",
            "field_definition_id",
            "contact_id",
            unique=True,
            sqlite_where=text("contact_id IS NOT NULL"),
            postgresql_where=text("contact_id IS NOT NULL"),
        ),
        Index(
            "ix_cfv_unique_lead",
            "organization_id",
            "field_definition_id",
            "lead_id",
            unique=True,
            sqlite_where=text("lead_id IS NOT NULL"),
            postgresql_where=text("lead_id IS NOT NULL"),
        ),
        Index(
            "ix_cfv_unique_opportunity",
            "organization_id",
            "field_definition_id",
            "opportunity_id",
            unique=True,
            sqlite_where=text("opportunity_id IS NOT NULL"),
            postgresql_where=text("opportunity_id IS NOT NULL"),
        ),
    )

    id: Mapped[str] = mapped_column(
        Uuid(as_uuid=False),
        primary_key=True,
        default=lambda: str(uuid.uuid4()),
    )
    organization_id: Mapped[str] = mapped_column(
        Uuid(as_uuid=False),
        index=True,
        nullable=False,
    )
    field_definition_id: Mapped[str] = mapped_column(
        Uuid(as_uuid=False),
        index=True,
        nullable=False,
    )
    entity_type: Mapped[str] = mapped_column(String(32), nullable=False)
    account_id: Mapped[Optional[str]] = mapped_column(
        Uuid(as_uuid=False),
        index=True,
        nullable=True,
    )
    contact_id: Mapped[Optional[str]] = mapped_column(
        Uuid(as_uuid=False),
        index=True,
        nullable=True,
    )
    lead_id: Mapped[Optional[str]] = mapped_column(
        Uuid(as_uuid=False),
        index=True,
        nullable=True,
    )
    opportunity_id: Mapped[Optional[str]] = mapped_column(
        Uuid(as_uuid=False),
        index=True,
        nullable=True,
    )
    value_text: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    value_integer: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    value_decimal: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(18, 4), nullable=True
    )
    currency_code: Mapped[Optional[str]] = mapped_column(String(3), nullable=True)
    value_boolean: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)
    value_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    value_json: Mapped[Optional[list[str]]] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        UTCDateTime(), nullable=False, default=utc_now
    )
    updated_at: Mapped[datetime] = mapped_column(
        UTCDateTime(), nullable=False, default=utc_now, onupdate=utc_now
    )


class CrmDuplicateRuleModel(Base):
    """Tenant-scoped CRM duplicate-prevention rule settings (CRM-014 P0)."""

    __tablename__ = "crm_duplicate_rules"
    __table_args__ = (
        UniqueConstraint(
            "organization_id",
            "entity_type",
            "match_field",
            name="uq_crm_dup_rules_org_entity_field",
        ),
    )

    id: Mapped[str] = mapped_column(
        Uuid(as_uuid=False),
        primary_key=True,
        default=lambda: str(uuid.uuid4()),
    )
    organization_id: Mapped[str] = mapped_column(
        Uuid(as_uuid=False),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    entity_type: Mapped[str] = mapped_column(String(32), nullable=False)
    match_field: Mapped[str] = mapped_column(String(32), nullable=False)
    is_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        UTCDateTime(), nullable=False, default=utc_now
    )
    updated_at: Mapped[datetime] = mapped_column(
        UTCDateTime(), nullable=False, default=utc_now, onupdate=utc_now
    )


class PipelineModel(Base):
    """Tenant-scoped configurable CRM pipeline."""

    __tablename__ = "pipelines"
    __table_args__ = (
        UniqueConstraint("organization_id", "id", name="uq_pipelines_org_id"),
        Index(
            "ix_pipelines_org_active_name_lower",
            "organization_id",
            text("lower(name)"),
            unique=True,
            sqlite_where=text("status = 'active'"),
            postgresql_where=text("status = 'active'"),
        ),
        Index(
            "ix_pipelines_org_active_default",
            "organization_id",
            unique=True,
            sqlite_where=text("is_default = 1 AND status = 'active'"),
            postgresql_where=text("is_default IS TRUE AND status = 'active'"),
        ),
    )

    id: Mapped[str] = mapped_column(
        Uuid(as_uuid=False),
        primary_key=True,
        default=lambda: str(uuid.uuid4()),
    )
    organization_id: Mapped[str] = mapped_column(
        Uuid(as_uuid=False),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_default: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="active", server_default="active"
    )
    archived_at: Mapped[Optional[datetime]] = mapped_column(UTCDateTime(), nullable=True)
    created_by_user_id: Mapped[Optional[str]] = mapped_column(
        Uuid(as_uuid=False),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        UTCDateTime(), nullable=False, default=utc_now
    )
    updated_at: Mapped[datetime] = mapped_column(
        UTCDateTime(), nullable=False, default=utc_now, onupdate=utc_now
    )


class PipelineStageModel(Base):
    """Ordered stage within a configurable tenant pipeline."""

    __tablename__ = "pipeline_stages"
    __table_args__ = (
        UniqueConstraint("organization_id", "id", name="uq_pipeline_stages_org_id"),
        UniqueConstraint(
            "organization_id",
            "pipeline_id",
            "id",
            name="uq_pipeline_stages_org_pipeline_id",
        ),
        ForeignKeyConstraint(
            ["organization_id", "pipeline_id"],
            ["pipelines.organization_id", "pipelines.id"],
            name="fk_pipeline_stages_org_pipeline",
            ondelete="CASCADE",
        ),
        Index(
            "ix_pipeline_stages_pipeline_order",
            "organization_id",
            "pipeline_id",
            "display_order",
        ),
        Index(
            "ix_pipeline_stages_active_name_lower",
            "organization_id",
            "pipeline_id",
            text("lower(name)"),
            unique=True,
            sqlite_where=text("is_active = 1"),
            postgresql_where=text("is_active IS TRUE"),
        ),
    )

    id: Mapped[str] = mapped_column(
        Uuid(as_uuid=False),
        primary_key=True,
        default=lambda: str(uuid.uuid4()),
    )
    organization_id: Mapped[str] = mapped_column(
        Uuid(as_uuid=False),
        index=True,
        nullable=False,
    )
    pipeline_id: Mapped[str] = mapped_column(
        Uuid(as_uuid=False),
        index=True,
        nullable=False,
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    stage_category: Mapped[str] = mapped_column(
        String(32), nullable=False, default="open", server_default="open"
    )
    display_order: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    required_fields_json: Mapped[list[str]] = mapped_column(
        JSON, nullable=False, default=list
    )
    requires_lost_reason: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=text("true")
    )
    deactivated_at: Mapped[Optional[datetime]] = mapped_column(
        UTCDateTime(), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        UTCDateTime(), nullable=False, default=utc_now
    )
    updated_at: Mapped[datetime] = mapped_column(
        UTCDateTime(), nullable=False, default=utc_now, onupdate=utc_now
    )


class OpportunityModel(Base):
    """Tenant-scoped Opportunity/Deal tracked across configurable pipeline stages."""

    __tablename__ = "opportunities"
    __table_args__ = (
        UniqueConstraint("organization_id", "id", name="uq_opportunities_org_id"),
        ForeignKeyConstraint(
            ["organization_id", "pipeline_id"],
            ["pipelines.organization_id", "pipelines.id"],
            name="fk_opportunities_org_pipeline",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["organization_id", "pipeline_id", "stage_id"],
            [
                "pipeline_stages.organization_id",
                "pipeline_stages.pipeline_id",
                "pipeline_stages.id",
            ],
            name="fk_opportunities_org_pipeline_stage",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["organization_id", "owner_membership_id"],
            ["organization_memberships.organization_id", "organization_memberships.id"],
            name="fk_opportunities_org_owner_membership",
            ondelete="NO ACTION",
        ),
        ForeignKeyConstraint(
            ["organization_id", "assigned_team_id"],
            ["teams.organization_id", "teams.id"],
            name="fk_opportunities_org_assigned_team",
            ondelete="NO ACTION",
        ),
        ForeignKeyConstraint(
            ["organization_id", "account_id"],
            ["accounts.organization_id", "accounts.id"],
            name="fk_opportunities_org_account",
            ondelete="NO ACTION",
        ),
        ForeignKeyConstraint(
            ["organization_id", "contact_id"],
            ["contacts.organization_id", "contacts.id"],
            name="fk_opportunities_org_contact",
            ondelete="NO ACTION",
        ),
        ForeignKeyConstraint(
            ["organization_id", "lead_id"],
            ["leads.organization_id", "leads.id"],
            name="fk_opportunities_org_lead",
            ondelete="NO ACTION",
        ),
        Index("ix_opportunities_org_status_created", "organization_id", "status", "created_at"),
        Index("ix_opportunities_org_pipeline_stage", "organization_id", "pipeline_id", "stage_id"),
        Index("ix_opportunities_org_owner", "organization_id", "owner_membership_id"),
        Index("ix_opportunities_org_team", "organization_id", "assigned_team_id"),
        Index("ix_opportunities_org_account", "organization_id", "account_id"),
        Index("ix_opportunities_org_contact", "organization_id", "contact_id"),
        Index("ix_opportunities_org_lead", "organization_id", "lead_id"),
    )

    id: Mapped[str] = mapped_column(
        Uuid(as_uuid=False),
        primary_key=True,
        default=lambda: str(uuid.uuid4()),
    )
    organization_id: Mapped[str] = mapped_column(
        Uuid(as_uuid=False),
        ForeignKey("organizations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    pipeline_id: Mapped[str] = mapped_column(
        Uuid(as_uuid=False),
        index=True,
        nullable=False,
    )
    stage_id: Mapped[str] = mapped_column(
        Uuid(as_uuid=False),
        index=True,
        nullable=False,
    )
    amount: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 4), nullable=True)
    currency_code: Mapped[Optional[str]] = mapped_column(String(3), nullable=True)
    expected_close_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    lost_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    closed_at: Mapped[Optional[datetime]] = mapped_column(UTCDateTime(), nullable=True)
    owner_membership_id: Mapped[Optional[str]] = mapped_column(
        Uuid(as_uuid=False),
        index=True,
        nullable=True,
    )
    assigned_team_id: Mapped[Optional[str]] = mapped_column(
        Uuid(as_uuid=False),
        index=True,
        nullable=True,
    )
    account_id: Mapped[Optional[str]] = mapped_column(
        Uuid(as_uuid=False),
        index=True,
        nullable=True,
    )
    contact_id: Mapped[Optional[str]] = mapped_column(
        Uuid(as_uuid=False),
        index=True,
        nullable=True,
    )
    lead_id: Mapped[Optional[str]] = mapped_column(
        Uuid(as_uuid=False),
        index=True,
        nullable=True,
    )
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="active", server_default="active"
    )
    archived_at: Mapped[Optional[datetime]] = mapped_column(UTCDateTime(), nullable=True)
    created_by_user_id: Mapped[Optional[str]] = mapped_column(
        Uuid(as_uuid=False),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        UTCDateTime(), nullable=False, default=utc_now
    )
    updated_at: Mapped[datetime] = mapped_column(
        UTCDateTime(), nullable=False, default=utc_now, onupdate=utc_now
    )
