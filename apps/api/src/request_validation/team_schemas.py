"""Pydantic request schemas for team and team membership endpoints."""

from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class CreateTeamRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=120)
    description: Optional[str] = Field(default=None, max_length=2000)


class UpdateTeamRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: Optional[str] = Field(default=None, min_length=1, max_length=120)
    description: Optional[str] = Field(default=None, max_length=2000)
    status: Optional[str] = Field(default=None, pattern="^(active|inactive)$")


class AddTeamMemberRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    membership_id: str = Field(min_length=1, max_length=64)
