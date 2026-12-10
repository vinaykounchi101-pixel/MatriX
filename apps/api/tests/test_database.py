"""Database configuration, readiness error handling, tenant context, and log redaction tests."""

from contextlib import contextmanager
import importlib.util
import json
import logging
from pathlib import Path
import sys
import types

from alembic.config import Config
from fastapi.testclient import TestClient
import pytest

from backend.platform.context import RequestContext, TenantContext
from backend.platform.errors.exceptions import ConfigurationError
from backend.platform.observability.logging import JsonLogFormatter
from backend.platform.persistence.database import Base, DatabaseConfig, create_session_manager
from src.config.settings import Settings, load_settings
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


def test_database_session_manager_normalizes_scheme_propagates_ssl_and_pool_recycle() -> None:
    manager = create_session_manager(
        DatabaseConfig(
            database_url="postgresql://postgres.proj:p%40ss%23word@db.example.supabase.co:5432/postgres?sslmode=require",
            connect_timeout=4,
        )
    )
    try:
        assert manager.engine.driver == "psycopg"
        assert (
            manager.engine.url.render_as_string(hide_password=False)
            == "postgresql+psycopg://postgres.proj:p%40ss%23word@db.example.supabase.co:5432/postgres?sslmode=require"
        )
        _args, connect_kwargs = manager.engine.dialect.create_connect_args(manager.engine.url)
        assert connect_kwargs["sslmode"] == "require"
        assert manager._config.connect_timeout == 4
        assert manager.engine.pool._pre_ping is True
        assert manager.engine.pool._recycle == 1800
    finally:
        manager.dispose()


def test_database_session_manager_rejects_insecure_remote_url_safely() -> None:
    with pytest.raises(ConfigurationError) as exc_info:
        create_session_manager(
            DatabaseConfig(
                database_url="postgresql://postgres:secretpass99@db.example.supabase.co:5432/postgres"
            )
        )
    assert "sslmode=require" in exc_info.value.message
    assert "secretpass99" not in exc_info.value.message
    assert "db.example.supabase.co" not in exc_info.value.message


def _load_alembic_env_module(monkeypatch: pytest.MonkeyPatch):
    import alembic
    import alembic.context  # noqa: F401

    repo_root = Path(__file__).resolve().parents[3]
    env_path = repo_root / "backend" / "migrations" / "env.py"
    alembic_ini = repo_root / "apps" / "api" / "alembic.ini"

    cfg = Config(str(alembic_ini))
    cfg.config_file_name = None

    @contextmanager
    def _noop_tx():
        yield

    stub_context = types.SimpleNamespace(
        config=cfg,
        is_offline_mode=lambda: True,
        configure=lambda **_kwargs: None,
        begin_transaction=_noop_tx,
        run_migrations=lambda: None,
    )
    monkeypatch.setattr(alembic, "context", stub_context)

    spec = importlib.util.spec_from_file_location("test_alembic_env_module", env_path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_alembic_env_matches_load_settings_and_fails_safely(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(Settings, "model_config", {**Settings.model_config, "env_file": None})
    monkeypatch.setenv(
        "DATABASE_URL",
        "postgresql://postgres.proj:p%40ss@db.example.supabase.co:5432/postgres?sslmode=require",
    )
    monkeypatch.setenv("JWT_SECRET_KEY", "test-only-secret-key-at-least-32-chars")

    env_module = _load_alembic_env_module(monkeypatch)
    expected_url = load_settings().DATABASE_URL
    assert env_module._resolve_database_url() == expected_url
    assert env_module._resolve_database_url().startswith("postgresql+psycopg://")

    monkeypatch.delenv("DATABASE_URL", raising=False)
    with pytest.raises(ConfigurationError) as exc_info:
        env_module._resolve_database_url(allow_offline_fallback=False)
    assert "DATABASE_URL" in exc_info.value.message
    assert env_module._resolve_database_url(allow_offline_fallback=True) == "postgresql+psycopg://localhost/matrix"

    monkeypatch.setenv(
        "DATABASE_URL",
        "postgresql://postgres:secretpw@db.example.supabase.co:5432/postgres",
    )
    with pytest.raises(ConfigurationError) as insecure_exc:
        env_module._resolve_database_url(allow_offline_fallback=False)
    assert "sslmode=require" in insecure_exc.value.message
    assert "secretpw" not in insecure_exc.value.message
    assert "db.example.supabase.co" not in insecure_exc.value.message

    env_source = (Path(__file__).resolve().parents[3] / "backend" / "migrations" / "env.py").read_text(
        encoding="utf-8"
    )
    assert "load_dotenv" not in env_source
    assert ".env" not in env_source


def test_migration_0009_chain_and_offline_postgresql_sql(
    capsys: pytest.CaptureFixture[str],
) -> None:
    from alembic import command
    from alembic.script import ScriptDirectory
    from backend.platform.persistence import models as _models  # noqa: F401

    repo_root = Path(__file__).resolve().parents[3]
    alembic_ini = repo_root / "apps" / "api" / "alembic.ini"
    cfg = Config(str(alembic_ini))

    script = ScriptDirectory.from_config(cfg)
    assert script.get_heads() == ["20261210_0009"]
    rev_0009 = script.get_revision("20261210_0009")
    assert rev_0009 is not None
    assert rev_0009.down_revision == "20261210_0008"

    capsys.readouterr()
    command.upgrade(cfg, "20261210_0008:20261210_0009", sql=True)
    up_sql = capsys.readouterr().out

    for table_name in Base.metadata.tables:
        assert f"ALTER TABLE public.{table_name} ENABLE ROW LEVEL SECURITY;" in up_sql
        assert f"'{table_name}'" in up_sql
    assert "public.alembic_version ENABLE ROW LEVEL SECURITY" in up_sql
    assert "'anon'" in up_sql
    assert "'authenticated'" in up_sql
    assert "'service_role'" in up_sql
    assert "ALTER DEFAULT PRIVILEGES FOR ROLE %I REVOKE EXECUTE ON FUNCTIONS FROM PUBLIC" in up_sql
    assert "ALTER DEFAULT PRIVILEGES FOR ROLE %I IN SCHEMA public REVOKE ALL ON TABLES FROM PUBLIC" in up_sql
    assert "ALTER DEFAULT PRIVILEGES FOR ROLE %I IN SCHEMA public REVOKE ALL ON SEQUENCES FROM PUBLIC" in up_sql
    assert "ALTER DEFAULT PRIVILEGES FOR ROLE %I IN SCHEMA public REVOKE ALL ON FUNCTIONS FROM PUBLIC" in up_sql
    assert "ALTER DEFAULT PRIVILEGES FOR ROLE %I IN SCHEMA public REVOKE ALL ON TABLES FROM %I" in up_sql
    assert "ALTER DEFAULT PRIVILEGES FOR ROLE %I IN SCHEMA public REVOKE ALL ON SEQUENCES FROM %I" in up_sql
    assert "ALTER DEFAULT PRIVILEGES FOR ROLE %I IN SCHEMA public REVOKE ALL ON FUNCTIONS FROM %I" in up_sql
    assert "REVOKE ALL ON ALL FUNCTIONS IN SCHEMA public FROM PUBLIC" in up_sql
    assert "REVOKE ALL ON ALL FUNCTIONS IN SCHEMA public FROM %I" in up_sql
    assert "REVOKE ALL ON FUNCTION public.prevent_audit_events_mutation() FROM PUBLIC" in up_sql
    assert "REVOKE ALL ON FUNCTION public.prevent_audit_events_mutation() FROM %I" in up_sql
    assert "REVOKE ALL ON TABLE public.%I FROM PUBLIC" in up_sql
    assert "CREATE OR REPLACE FUNCTION public.prevent_audit_events_mutation()" in up_sql
    assert "BEFORE UPDATE OR DELETE ON public.audit_events" in up_sql
    assert "BEFORE TRUNCATE ON public.audit_events" in up_sql
    assert "FORCE ROW LEVEL SECURITY" not in up_sql
    assert ";;" not in up_sql

    command.downgrade(cfg, "20261210_0009:20261210_0008", sql=True)
    down_sql = capsys.readouterr().out

    assert "DROP TRIGGER IF EXISTS trg_audit_events_prevent_truncate ON public.audit_events;" in down_sql
    assert "DROP TRIGGER IF EXISTS trg_audit_events_prevent_update_delete ON public.audit_events;" in down_sql
    assert "DROP FUNCTION IF EXISTS public.prevent_audit_events_mutation();" in down_sql
    for table_name in Base.metadata.tables:
        assert f"ALTER TABLE public.{table_name} DISABLE ROW LEVEL SECURITY;" in down_sql
    assert "ALTER DEFAULT PRIVILEGES FOR ROLE %I GRANT EXECUTE ON FUNCTIONS TO PUBLIC" in down_sql
    assert "ALTER DEFAULT PRIVILEGES FOR ROLE %I IN SCHEMA public GRANT ALL ON TABLES TO %I" in down_sql
    assert "ALTER DEFAULT PRIVILEGES FOR ROLE %I IN SCHEMA public GRANT ALL ON SEQUENCES TO %I" in down_sql
    assert "ALTER DEFAULT PRIVILEGES FOR ROLE %I IN SCHEMA public GRANT ALL ON FUNCTIONS TO %I" in down_sql
    assert "GRANT ALL ON TABLE public.%I TO %I" in down_sql
    assert "GRANT ALL ON TABLE public.%I TO PUBLIC" not in down_sql
    assert "GRANT ALL ON ALL TABLES IN SCHEMA public TO PUBLIC" not in down_sql
    assert "DROP TABLE" not in down_sql
    assert "TRUNCATE" not in down_sql
    assert ";;" not in down_sql

    # Full chain offline generation (base -> head -> base)
    command.upgrade(cfg, "head", sql=True)
    full_up_sql = capsys.readouterr().out
    assert "20261210_0009" in full_up_sql

    command.downgrade(cfg, "20261210_0009:base", sql=True)
    full_down_sql = capsys.readouterr().out
    assert "DROP TABLE users;" in full_down_sql



