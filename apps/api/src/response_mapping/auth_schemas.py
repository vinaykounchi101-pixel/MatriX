"""Pydantic response schemas for authentication and current-user endpoints."""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel


class UserResponse(BaseModel):
    id: str
    email: str
    full_name: str
    is_active: bool
    is_platform_super_admin: bool
    created_at: datetime


class AuthSessionResponse(BaseModel):
    user: UserResponse
    token_type: str = "bearer"
    access_token: Optional[str] = None
    refresh_token: Optional[str] = None
    active_organization_id: Optional[str] = None


class MembershipSummaryResponse(BaseModel):
    membership_id: str
    organization_id: str
    organization_name: str
    organization_slug: str
    industry_key: str
    organization_status: str
    role_code: str
    membership_status: str
    permissions: list[str]


class CurrentUserResponse(BaseModel):
    user: UserResponse
    active_organization_id: Optional[str] = None
    active_role_code: Optional[str] = None
    active_permissions: list[str]
    memberships: list[MembershipSummaryResponse]


class LogoutResponse(BaseModel):
    status: str = "logged_out"
