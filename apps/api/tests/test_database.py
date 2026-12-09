"""Database configuration, readiness error handling, tenant context, and log redaction tests."""

import json
import logging

from fastapi.testclient import TestClient
import pytest

from backend.platform.context import RequestContext, TenantContext
from backend.platform.observability.logging import JsonLogFormatter
from backend.platform.persistence.database import Base, DatabaseConfig, create_session_manager
from src.config.settings import Settings
from src.entrypoint.app_factory import create_app


def test_sqlalchemy_base_metadata_uses_naming_conventions() -> None:
    assert "pk" in Base.metadata.naming_convention
    assert "fk" in Base.metadata.naming_convention


def test_database_session_manager_lifecycle(test_settings: Settings) -> None:
    manager = create_session_manager(
        DatabaseConfig(
            database_url=test_settings.DATABASE_URL,
            connect_timeout=test_settings.DB_CONNECT_TIMEOUT,
        )
    )
    assert str(manager.engine.url).startswith("postgresql+psycopg://")
    manager.dispose()


def test_readiness_returns_503_when_database_unconfigured(test_settings: Settings) -> None:
    app = create_app(settings=test_settings, init_db=False)
    with TestClient(app) as client:
        response = client.get("/api/v1/ready")
    assert response.status_code == 503
    payload = response.json()
    assert payload["error"]["code"] == "DATABASE_UNAVAILABLE"
    assert "placeholder" not in json.dumps(payload)


def test_readiness_returns_503_when_database_unreachable(
    test_settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    app = create_app(settings=test_settings, init_db=True)
    with TestClient(app) as client:
        monkeypatch.setattr(
            app.state.db_session_manager,
            "ping",
            lambda: (False, "OperationalError"),
        )
        response = client.get("/api/v1/ready")
    assert response.status_code == 503
    payload = response.json()
    assert payload["error"]["code"] == "DATABASE_UNAVAILABLE"
    assert payload["error"]["details"]["error_type"] == "OperationalError"


def test_readiness_returns_200_when_database_reachable(
    test_settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    app = create_app(settings=test_settings, init_db=True)
    with TestClient(app) as client:
        monkeypatch.setattr(
            app.state.db_session_manager,
            "ping",
            lambda: (True, None),
        )
        response = client.get("/api/v1/ready")
    assert response.status_code == 200
    assert response.json()["status"] == "ready"
    assert response.json()["database"] == "connected"


def test_request_context_fails_closed_without_tenant() -> None:
    ctx = RequestContext(correlation_id="corr-1")
    with pytest.raises(ValueError):
        ctx.require_tenant_id()

    scoped = RequestContext(correlation_id="corr-2", tenant=TenantContext("org-123"))
    assert scoped.require_tenant_id() == "org-123"


def test_json_log_formatter_redacts_secrets() -> None:
    formatter = JsonLogFormatter()
    record = logging.LogRecord(
        name="test",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg="Connecting to postgresql+psycopg://postgres:supersecret@db.example.com:5432/postgres",
        args=(),
        exc_info=None,
    )
    record.extra_fields = {"api_key": "secret-val", "environment": "test"}
    formatted = formatter.format(record)
    assert "supersecret" not in formatted
    assert "secret-val" not in formatted
    assert "[REDACTED]" in formatted

