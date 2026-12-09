"""Pydantic response schemas for teams and team memberships."""

from datetime import datetime
from typing import Optional

from pydantic import BaseModel


class TeamResponse(BaseModel):
    id: str
    organization_id: str
    name: str
    description: Optional[str]
    status: str
    created_at: datetime
    updated_at: datetime


class TeamMemberResponse(BaseModel):
    team_membership_id: str
    team_id: str
    organization_id: str
    membership_id: str
    user_id: str
    email: str
    full_name: str
    role_code: str
    status: str
    joined_at: datetime
    removed_at: Optional[datetime]
