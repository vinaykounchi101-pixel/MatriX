"""Pydantic response schemas for organizations, memberships, and platform admin."""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel


class OrganizationResponse(BaseModel):
    id: str
    name: str
    slug: str
    industry_key: str
    status: str
    owner_user_id: str
    created_at: datetime


class OrganizationListItemResponse(BaseModel):
    organization: OrganizationResponse
    membership_id: str
    role_code: str
    membership_status: str
    permissions: list[str]


class SwitchOrganizationResponse(BaseModel):
    organization: OrganizationResponse
    membership_id: str
    role_code: str
    permissions: list[str]
    access_token: Optional[str] = None


class OrganizationMemberResponse(BaseModel):
    membership_id: str
    organization_id: str
    user_id: str
    email: str
    full_name: str
    role_code: str
    status: str
    created_at: datetime


class PlatformOverviewResponse(BaseModel):
    total_users: int
    total_organizations: int
