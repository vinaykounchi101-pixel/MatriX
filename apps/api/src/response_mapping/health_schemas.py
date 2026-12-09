"""API response models for P0 health, readiness, and error envelopes."""

from typing import Any, Optional

from pydantic import BaseModel


class HealthResponse(BaseModel):
    status: str
    service: str
    environment: str
    timestamp: str
    api_version: Optional[str] = None


class ReadinessResponse(BaseModel):
    status: str
    database: str
    timestamp: str


class ErrorDetail(BaseModel):
    code: str
    message: str
    correlation_id: str
    details: dict[str, Any] = {}


class ErrorEnvelope(BaseModel):
    error: ErrorDetail

