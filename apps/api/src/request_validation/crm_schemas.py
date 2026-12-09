"""Pydantic request schemas for CRM Accounts, Contacts, Account-Contacts, and Custom Fields."""

from datetime import date
from decimal import Decimal
from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, Field, StrictBool


class CreateAccountRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=200)
    account_type: str = Field(default="customer", min_length=1, max_length=64)
    entity_type: str = Field(default="organization", pattern="^(person|organization)$")
    industry: Optional[str] = Field(default=None, max_length=100)
    website: Optional[str] = Field(default=None, max_length=500)
    email: Optional[str] = Field(default=None, max_length=320)
    phone: Optional[str] = Field(default=None, max_length=40)
    description: Optional[str] = Field(default=None, max_length=5000)
    billing_address: Optional[dict[str, Any]] = None
    shipping_address: Optional[dict[str, Any]] = None
    owner_membership_id: Optional[str] = Field(default=None, max_length=64)
    custom_fields: Optional[dict[str, Any]] = None


class UpdateAccountRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: Optional[str] = Field(default=None, min_length=1, max_length=200)
    account_type: Optional[str] = Field(default=None, min_length=1, max_length=64)
    entity_type: Optional[str] = Field(default=None, pattern="^(person|organization)$")
    industry: Optional[str] = Field(default=None, max_length=100)
    website: Optional[str] = Field(default=None, max_length=500)
    email: Optional[str] = Field(default=None, max_length=320)
    phone: Optional[str] = Field(default=None, max_length=40)
    description: Optional[str] = Field(default=None, max_length=5000)
    billing_address: Optional[dict[str, Any]] = None
    shipping_address: Optional[dict[str, Any]] = None
    owner_membership_id: Optional[str] = Field(default=None, max_length=64)
    custom_fields: Optional[dict[str, Any]] = None


class CreateContactRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    first_name: str = Field(min_length=1, max_length=120)
    last_name: Optional[str] = Field(default=None, max_length=120)
    display_name: Optional[str] = Field(default=None, max_length=250)
    email: Optional[str] = Field(default=None, max_length=320)
    phone: Optional[str] = Field(default=None, max_length=40)
    alternate_phone: Optional[str] = Field(default=None, max_length=40)
    description: Optional[str] = Field(default=None, max_length=5000)
    owner_membership_id: Optional[str] = Field(default=None, max_length=64)
    custom_fields: Optional[dict[str, Any]] = None


class UpdateContactRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    first_name: Optional[str] = Field(default=None, min_length=1, max_length=120)
    last_name: Optional[str] = Field(default=None, max_length=120)
    display_name: Optional[str] = Field(default=None, max_length=250)
    email: Optional[str] = Field(default=None, max_length=320)
    phone: Optional[str] = Field(default=None, max_length=40)
    alternate_phone: Optional[str] = Field(default=None, max_length=40)
    description: Optional[str] = Field(default=None, max_length=5000)
    owner_membership_id: Optional[str] = Field(default=None, max_length=64)
    custom_fields: Optional[dict[str, Any]] = None


class LinkAccountContactRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    contact_id: str = Field(min_length=1, max_length=64)
    job_title: Optional[str] = Field(default=None, max_length=150)
    department: Optional[str] = Field(default=None, max_length=120)
    relationship_type: str = Field(default="employee", min_length=1, max_length=64)
    is_primary: bool = False
    start_date: Optional[date] = None
    end_date: Optional[date] = None


class UpdateAccountContactRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    job_title: Optional[str] = Field(default=None, max_length=150)
    department: Optional[str] = Field(default=None, max_length=120)
    relationship_type: Optional[str] = Field(default=None, min_length=1, max_length=64)
    is_primary: Optional[bool] = None
    start_date: Optional[date] = None
    end_date: Optional[date] = None


class EndAccountContactRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    end_date: Optional[date] = None


class CreateCustomFieldDefinitionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    entity_type: str = Field(min_length=1, max_length=32)
    field_key: str = Field(min_length=2, max_length=64)
    label: str = Field(min_length=1, max_length=120)
    field_type: str = Field(min_length=1, max_length=32)
    is_required: bool = False
    options: Optional[list[str]] = None


class UpdateCustomFieldDefinitionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    label: Optional[str] = Field(default=None, min_length=1, max_length=120)
    is_required: Optional[bool] = None
    options: Optional[list[str]] = None


class CreateLeadRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    first_name: str = Field(min_length=1, max_length=120)
    last_name: Optional[str] = Field(default=None, max_length=120)
    display_name: Optional[str] = Field(default=None, max_length=250)
    company_name: Optional[str] = Field(default=None, max_length=200)
    email: Optional[str] = Field(default=None, max_length=320)
    phone: Optional[str] = Field(default=None, max_length=40)
    alternate_phone: Optional[str] = Field(default=None, max_length=40)
    website: Optional[str] = Field(default=None, max_length=500)
    industry: Optional[str] = Field(default=None, max_length=100)
    source: Optional[str] = Field(default=None, max_length=64)
    lead_status: str = Field(default="new", min_length=1, max_length=32)
    description: Optional[str] = Field(default=None, max_length=5000)
    owner_membership_id: Optional[str] = Field(default=None, max_length=64)
    assigned_team_id: Optional[str] = Field(default=None, max_length=64)
    custom_fields: Optional[dict[str, Any]] = None


class StageDefinitionInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=120)
    stage_category: str = Field(default="open", pattern="^(open|won|lost)$")
    required_fields: list[str] = Field(default_factory=list, max_length=30)
    requires_lost_reason: StrictBool = False


class CreatePipelineRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=120)
    description: Optional[str] = Field(default=None, max_length=2000)
    is_default: StrictBool = False
    stages: Optional[list[StageDefinitionInput]] = Field(default=None, min_length=1, max_length=30)


class UpdatePipelineRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: Optional[str] = Field(default=None, min_length=1, max_length=120)
    description: Optional[str] = Field(default=None, max_length=2000)
    is_default: Optional[StrictBool] = None


class CreateStageRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=120)
    stage_category: str = Field(default="open", pattern="^(open|won|lost)$")
    display_order: Optional[int] = Field(default=None, ge=1, le=500)
    required_fields: list[str] = Field(default_factory=list, max_length=30)
    requires_lost_reason: StrictBool = False


class UpdateStageRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: Optional[str] = Field(default=None, min_length=1, max_length=120)
    stage_category: Optional[str] = Field(default=None, pattern="^(open|won|lost)$")
    required_fields: Optional[list[str]] = Field(default=None, max_length=30)
    requires_lost_reason: Optional[StrictBool] = None


class ReorderStagesRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    stage_ids: list[str] = Field(min_length=1, max_length=50)


class CreateOpportunityRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=1, max_length=200)
    description: Optional[str] = Field(default=None, max_length=5000)
    pipeline_id: Optional[str] = Field(default=None, max_length=64)
    stage_id: Optional[str] = Field(default=None, max_length=64)
    amount: Optional[Decimal] = None
    currency_code: Optional[str] = Field(default=None, max_length=8)
    expected_close_date: Optional[date] = None
    lost_reason: Optional[str] = Field(default=None, max_length=2000)
    owner_membership_id: Optional[str] = Field(default=None, max_length=64)
    assigned_team_id: Optional[str] = Field(default=None, max_length=64)
    account_id: Optional[str] = Field(default=None, max_length=64)
    contact_id: Optional[str] = Field(default=None, max_length=64)
    lead_id: Optional[str] = Field(default=None, max_length=64)
    custom_fields: Optional[dict[str, Any]] = None


class UpdateOpportunityRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: Optional[str] = Field(default=None, min_length=1, max_length=200)
    description: Optional[str] = Field(default=None, max_length=5000)
    pipeline_id: Optional[str] = Field(default=None, max_length=64)
    stage_id: Optional[str] = Field(default=None, max_length=64)
    amount: Optional[Decimal] = None
    currency_code: Optional[str] = Field(default=None, max_length=8)
    expected_close_date: Optional[date] = None
    lost_reason: Optional[str] = Field(default=None, max_length=2000)
    owner_membership_id: Optional[str] = Field(default=None, max_length=64)
    assigned_team_id: Optional[str] = Field(default=None, max_length=64)
    account_id: Optional[str] = Field(default=None, max_length=64)
    contact_id: Optional[str] = Field(default=None, max_length=64)
    lead_id: Optional[str] = Field(default=None, max_length=64)
    custom_fields: Optional[dict[str, Any]] = None


class TransitionOpportunityStageRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    stage_id: str = Field(min_length=1, max_length=64)
    pipeline_id: Optional[str] = Field(default=None, max_length=64)
    amount: Optional[Decimal] = None
    currency_code: Optional[str] = Field(default=None, max_length=8)
    expected_close_date: Optional[date] = None
    lost_reason: Optional[str] = Field(default=None, max_length=2000)
    description: Optional[str] = Field(default=None, max_length=5000)
    custom_fields: Optional[dict[str, Any]] = None


class UpdateLeadRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    first_name: Optional[str] = Field(default=None, min_length=1, max_length=120)
    last_name: Optional[str] = Field(default=None, max_length=120)
    display_name: Optional[str] = Field(default=None, max_length=250)
    company_name: Optional[str] = Field(default=None, max_length=200)
    email: Optional[str] = Field(default=None, max_length=320)
    phone: Optional[str] = Field(default=None, max_length=40)
    alternate_phone: Optional[str] = Field(default=None, max_length=40)
    website: Optional[str] = Field(default=None, max_length=500)
    industry: Optional[str] = Field(default=None, max_length=100)
    source: Optional[str] = Field(default=None, max_length=64)
    lead_status: Optional[str] = Field(default=None, min_length=1, max_length=32)
    description: Optional[str] = Field(default=None, max_length=5000)
    owner_membership_id: Optional[str] = Field(default=None, max_length=64)
    assigned_team_id: Optional[str] = Field(default=None, max_length=64)
    custom_fields: Optional[dict[str, Any]] = None


class StageDefinitionInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=120)
    stage_category: str = Field(default="open", pattern="^(open|won|lost)$")
    required_fields: list[str] = Field(default_factory=list, max_length=30)
    requires_lost_reason: StrictBool = False


class CreatePipelineRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=120)
    description: Optional[str] = Field(default=None, max_length=2000)
    is_default: StrictBool = False
    stages: Optional[list[StageDefinitionInput]] = Field(default=None, min_length=1, max_length=30)


class UpdatePipelineRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: Optional[str] = Field(default=None, min_length=1, max_length=120)
    description: Optional[str] = Field(default=None, max_length=2000)
    is_default: Optional[StrictBool] = None


class CreateStageRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=120)
    stage_category: str = Field(default="open", pattern="^(open|won|lost)$")
    display_order: Optional[int] = Field(default=None, ge=1, le=500)
    required_fields: list[str] = Field(default_factory=list, max_length=30)
    requires_lost_reason: StrictBool = False


class UpdateStageRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: Optional[str] = Field(default=None, min_length=1, max_length=120)
    stage_category: Optional[str] = Field(default=None, pattern="^(open|won|lost)$")
    required_fields: Optional[list[str]] = Field(default=None, max_length=30)
    requires_lost_reason: Optional[StrictBool] = None


class ReorderStagesRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    stage_ids: list[str] = Field(min_length=1, max_length=50)


class CreateOpportunityRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=1, max_length=200)
    description: Optional[str] = Field(default=None, max_length=5000)
    pipeline_id: Optional[str] = Field(default=None, max_length=64)
    stage_id: Optional[str] = Field(default=None, max_length=64)
    amount: Optional[Decimal] = None
    currency_code: Optional[str] = Field(default=None, max_length=8)
    expected_close_date: Optional[date] = None
    lost_reason: Optional[str] = Field(default=None, max_length=2000)
    owner_membership_id: Optional[str] = Field(default=None, max_length=64)
    assigned_team_id: Optional[str] = Field(default=None, max_length=64)
    account_id: Optional[str] = Field(default=None, max_length=64)
    contact_id: Optional[str] = Field(default=None, max_length=64)
    lead_id: Optional[str] = Field(default=None, max_length=64)
    custom_fields: Optional[dict[str, Any]] = None


class UpdateOpportunityRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: Optional[str] = Field(default=None, min_length=1, max_length=200)
    description: Optional[str] = Field(default=None, max_length=5000)
    pipeline_id: Optional[str] = Field(default=None, max_length=64)
    stage_id: Optional[str] = Field(default=None, max_length=64)
    amount: Optional[Decimal] = None
    currency_code: Optional[str] = Field(default=None, max_length=8)
    expected_close_date: Optional[date] = None
    lost_reason: Optional[str] = Field(default=None, max_length=2000)
    owner_membership_id: Optional[str] = Field(default=None, max_length=64)
    assigned_team_id: Optional[str] = Field(default=None, max_length=64)
    account_id: Optional[str] = Field(default=None, max_length=64)
    contact_id: Optional[str] = Field(default=None, max_length=64)
    lead_id: Optional[str] = Field(default=None, max_length=64)
    custom_fields: Optional[dict[str, Any]] = None


class TransitionOpportunityStageRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    stage_id: str = Field(min_length=1, max_length=64)
    pipeline_id: Optional[str] = Field(default=None, max_length=64)
    amount: Optional[Decimal] = None
    currency_code: Optional[str] = Field(default=None, max_length=8)
    expected_close_date: Optional[date] = None
    lost_reason: Optional[str] = Field(default=None, max_length=2000)
    description: Optional[str] = Field(default=None, max_length=5000)
    custom_fields: Optional[dict[str, Any]] = None
