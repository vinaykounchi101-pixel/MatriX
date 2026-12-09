"""Pydantic request schemas for organization and membership endpoints."""

from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, StrictBool, field_validator

from backend.platform.authorization import RoleCode
from src.request_validation.auth_schemas import _validate_email_format


class CreateOrganizationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=2, max_length=150)
    slug: Optional[str] = Field(default=None, min_length=2, max_length=160)
    industry_key: str = Field(default="general", min_length=2, max_length=64)

    @field_validator("name")
    @classmethod
    def check_name(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Organization name must be at least 2 characters.")
        return cleaned


class UpdateOrganizationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: Optional[str] = Field(default=None, min_length=2, max_length=150)
    industry_key: Optional[str] = Field(default=None, min_length=2, max_length=64)


class SwitchOrganizationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    organization_id: str = Field(min_length=1, max_length=64)


class AddMemberRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    email: str = Field(min_length=3, max_length=320)
    role_code: RoleCode = RoleCode.EMPLOYEE

    @field_validator("email")
    @classmethod
    def check_email(cls, value: str) -> str:
        return _validate_email_format(value)


class UpdateMemberRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    role_code: Optional[RoleCode] = None
    status: Optional[str] = Field(default=None, pattern="^(active|suspended|deactivated)$")


class DuplicateRuleUpdateItem(BaseModel):
    model_config = ConfigDict(extra="forbid")

    entity_type: str = Field(min_length=1, max_length=32)
    match_field: str = Field(min_length=1, max_length=64)
    is_enabled: StrictBool


class UpdateDuplicateRulesRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    rules: list[DuplicateRuleUpdateItem] = Field(min_length=1, max_length=20)
