"""Shared Pydantic request validation models for API transport."""

from pydantic import BaseModel, ConfigDict, Field


class HealthQueryParams(BaseModel):
    """Validated query parameters for health inspection endpoints."""

    model_config = ConfigDict(extra="forbid")

    verbose: bool = Field(
        default=False,
        description="Include non-sensitive runtime metadata in the health response.",
    )

