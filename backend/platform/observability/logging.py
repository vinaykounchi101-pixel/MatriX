"""Structured logging foundation with correlation ID propagation and secret redaction."""

from contextvars import ContextVar
from datetime import datetime, timezone
import json
import logging
import re
from typing import Any

correlation_id_ctx: ContextVar[str] = ContextVar("correlation_id", default="-")

_SENSITIVE_KEY_MARKERS = (
    "password",
    "passwd",
    "secret",
    "token",
    "authorization",
    "api_key",
    "apikey",
    "database_url",
    "dsn",
    "cookie",
)
_DSN_CREDENTIAL_PATTERN = re.compile(r"(postgresql(?:\+\w+)?://[^:\s]+:)([^@\s]+)(@)")


def _redact_text(value: str) -> str:
    return _DSN_CREDENTIAL_PATTERN.sub(r"\1***\3", value)


def _redact_mapping(data: dict[str, Any]) -> dict[str, Any]:
    sanitized: dict[str, Any] = {}
    for key, value in data.items():
        lowered = key.lower()
        if any(marker in lowered for marker in _SENSITIVE_KEY_MARKERS):
            sanitized[key] = "[REDACTED]"
        elif isinstance(value, dict):
            sanitized[key] = _redact_mapping(value)
        elif isinstance(value, str):
            sanitized[key] = _redact_text(value)
        else:
            sanitized[key] = value
    return sanitized


class JsonLogFormatter(logging.Formatter):
    """Formats log records as single-line JSON with correlation IDs and redaction."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "correlation_id": getattr(record, "correlation_id", correlation_id_ctx.get()),
            "message": _redact_text(record.getMessage()),
        }
        extra_fields = getattr(record, "extra_fields", None)
        if isinstance(extra_fields, dict):
            payload["context"] = _redact_mapping(extra_fields)
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, default=str)


def configure_logging(level: str = "INFO") -> None:
    """Configure root logger for structured JSON output."""
    numeric_level = getattr(logging, level.upper(), logging.INFO)
    handler = logging.StreamHandler()
    handler.setFormatter(JsonLogFormatter())

    root_logger = logging.getLogger()
    root_logger.handlers.clear()
    root_logger.addHandler(handler)
    root_logger.setLevel(numeric_level)


def get_logger(name: str) -> logging.Logger:
    """Return a module logger."""
    return logging.getLogger(name)

