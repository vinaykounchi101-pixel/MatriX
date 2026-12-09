"""Pydantic response schemas for CRM Accounts, Contacts, Relationships, and Custom Fields."""

from datetime import date, datetime
from typing import Any, Optional

from pydantic import BaseModel


class AccountResponse(BaseModel):
    id: str
    organization_id: str
    name: str
    account_type: str
    entity_type: str
    industry: Optional[str]
    website: Optional[str]
    email: Optional[str]
    phone: Optional[str]
    description: Optional[str]
    billing_address: Optional[dict[str, Any]]
    shipping_address: Optional[dict[str, Any]]
    owner_membership_id: Optional[str]
    status: str
    archived_at: Optional[datetime]
    created_by_user_id: Optional[str]
    created_at: datetime
    updated_at: datetime
    custom_fields: dict[str, Any]


class AccountListResponse(BaseModel):
    items: list[AccountResponse]
    total: int
    limit: int
    offset: int


class ContactResponse(BaseModel):
    id: str
    organization_id: str
    first_name: str
    last_name: Optional[str]
    display_name: str
    email: Optional[str]
    phone: Optional[str]
    alternate_phone: Optional[str]
    description: Optional[str]
    owner_membership_id: Optional[str]
    status: str
    archived_at: Optional[datetime]
    created_by_user_id: Optional[str]
    created_at: datetime
    updated_at: datetime
    custom_fields: dict[str, Any]


class ContactListResponse(BaseModel):
    items: list[ContactResponse]
    total: int
    limit: int
    offset: int


class AccountContactResponse(BaseModel):
    id: str
    organization_id: str
    account_id: str
    contact_id: str
    job_title: Optional[str]
    department: Optional[str]
    relationship_type: str
    is_primary: bool
    start_date: Optional[date]
    end_date: Optional[date]
    status: str
    created_at: datetime
    updated_at: datetime
    contact_display_name: Optional[str] = None
    contact_email: Optional[str] = None
    account_name: Optional[str] = None


class CustomFieldDefinitionResponse(BaseModel):
    id: str
    organization_id: str
    entity_type: str
    field_key: str
    label: str
    field_type: str
    is_required: bool
    options: Optional[list[str]]
    status: str
    archived_at: Optional[datetime]
    created_at: datetime
    updated_at: datetime


class LeadResponse(BaseModel):
    id: str
    organization_id: str
    first_name: str
    last_name: Optional[str]
    display_name: str
    company_name: Optional[str]
    email: Optional[str]
    phone: Optional[str]
    alternate_phone: Optional[str]
    website: Optional[str]
    industry: Optional[str]
    source: Optional[str]
    lead_status: str
    description: Optional[str]
    owner_membership_id: Optional[str]
    assigned_team_id: Optional[str]
    status: str
    archived_at: Optional[datetime]
    created_by_user_id: Optional[str]
    created_at: datetime
    updated_at: datetime
    custom_fields: dict[str, Any]


class LeadListResponse(BaseModel):
    items: list[LeadResponse]
    total: int
    limit: int
    offset: int


class LeadHistoryEventResponse(BaseModel):
    id: str
    event_type: str
    actor_user_id: Optional[str]
    outcome: str
    correlation_id: str
    metadata: dict[str, Any]
    created_at: datetime


class PipelineStageResponse(BaseModel):
    id: str
    organization_id: str
    pipeline_id: str
    name: str
    stage_category: str
    display_order: int
    required_fields: list[str]
    requires_lost_reason: bool
    is_active: bool
    deactivated_at: Optional[datetime]
    created_at: datetime
    updated_at: datetime


class PipelineResponse(BaseModel):
    id: str
    organization_id: str
    name: str
    description: Optional[str]
    is_default: bool
    status: str
    archived_at: Optional[datetime]
    created_by_user_id: Optional[str]
    created_at: datetime
    updated_at: datetime
    stages: list[PipelineStageResponse]


class OpportunityResponse(BaseModel):
    id: str
    organization_id: str
    title: str
    description: Optional[str]
    pipeline_id: str
    pipeline_name: Optional[str]
    stage_id: str
    stage_name: Optional[str]
    stage_category: Optional[str]
    amount: Optional[str]
    currency_code: Optional[str]
    expected_close_date: Optional[date]
    lost_reason: Optional[str]
    closed_at: Optional[datetime]
    owner_membership_id: Optional[str]
    assigned_team_id: Optional[str]
    account_id: Optional[str]
    contact_id: Optional[str]
    lead_id: Optional[str]
    status: str
    archived_at: Optional[datetime]
    created_by_user_id: Optional[str]
    created_at: datetime
    updated_at: datetime
    custom_fields: dict[str, Any]


class OpportunityListResponse(BaseModel):
    items: list[OpportunityResponse]
    total: int
    limit: int
    offset: int


class OpportunityHistoryEventResponse(BaseModel):
    id: str
    event_type: str
    actor_user_id: Optional[str]
    outcome: str
    correlation_id: str
    metadata: dict[str, Any]
    created_at: datetime
