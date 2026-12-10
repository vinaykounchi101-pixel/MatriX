"""Configuration validation tests."""

import json

import pytest

from backend.platform.errors.exceptions import ConfigurationError
from src.config.settings import Settings, load_settings


def test_valid_settings_load(test_settings: Settings) -> None:
    assert test_settings.APP_NAME == "MatriX API Test"
    assert test_settings.API_V1_PREFIX == "/api/v1"
    assert test_settings.CORS_ALLOWED_ORIGINS == ["http://localhost:3000"]


def test_missing_database_url_fails_with_clear_error(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setenv("JWT_SECRET_KEY", "test-only-secret-key-at-least-32-chars")
    monkeypatch.setattr(Settings, "model_config", {**Settings.model_config, "env_file": None})
    with pytest.raises(ConfigurationError) as exc_info:
        load_settings()
    assert exc_info.value.code == "CONFIGURATION_ERROR"
    assert "DATABASE_URL" in exc_info.value.message


def test_invalid_database_scheme_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", "mysql://user:pass@localhost:3306/db")
    monkeypatch.setenv("JWT_SECRET_KEY", "test-only-secret-key-at-least-32-chars")
    monkeypatch.setattr(Settings, "model_config", {**Settings.model_config, "env_file": None})
    with pytest.raises(ConfigurationError) as exc_info:
        load_settings()
    assert "DATABASE_URL" in exc_info.value.message


def test_wildcard_cors_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(
        "DATABASE_URL",
        "postgresql+psycopg://postgres:placeholder@127.0.0.1:5432/matrix_test",
    )
    monkeypatch.setenv("JWT_SECRET_KEY", "test-only-secret-key-at-least-32-chars")
    monkeypatch.setenv("CORS_ALLOWED_ORIGINS", "*")
    monkeypatch.setattr(Settings, "model_config", {**Settings.model_config, "env_file": None})
    with pytest.raises(ConfigurationError) as exc_info:
        load_settings()
    assert "CORS_ALLOWED_ORIGINS" in exc_info.value.message


def test_invalid_log_level_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(
        "DATABASE_URL",
        "postgresql+psycopg://postgres:placeholder@127.0.0.1:5432/matrix_test",
    )
    monkeypatch.setenv("JWT_SECRET_KEY", "test-only-secret-key-at-least-32-chars")
    monkeypatch.setenv("LOG_LEVEL", "VERBOSE")
    monkeypatch.setattr(Settings, "model_config", {**Settings.model_config, "env_file": None})
    with pytest.raises(ConfigurationError) as exc_info:
        load_settings()
    assert "LOG_LEVEL" in exc_info.value.message


def test_missing_jwt_secret_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(
        "DATABASE_URL",
        "postgresql+psycopg://postgres:placeholder@127.0.0.1:5432/matrix_test",
    )
    monkeypatch.delenv("JWT_SECRET_KEY", raising=False)
    monkeypatch.setattr(Settings, "model_config", {**Settings.model_config, "env_file": None})
    with pytest.raises(ConfigurationError) as exc_info:
        load_settings()
    assert "JWT_SECRET_KEY" in exc_info.value.message


@pytest.mark.parametrize(
    "sslmode",
    ["require", "verify-full"],
)
def test_remote_postgres_url_with_tls_allowed(
    monkeypatch: pytest.MonkeyPatch, sslmode: str
) -> None:
    monkeypatch.setenv(
        "DATABASE_URL",
        f"postgresql+psycopg://postgres.proj:test-placeholder@aws-0.pooler.supabase.com:5432/postgres?sslmode={sslmode}",
    )
    monkeypatch.setenv("JWT_SECRET_KEY", "test-only-secret-key-at-least-32-chars")
    monkeypatch.setattr(Settings, "model_config", {**Settings.model_config, "env_file": None})

    loaded = load_settings()
    assert loaded.DATABASE_URL.startswith("postgresql+psycopg://")
    assert f"sslmode={sslmode}" in loaded.DATABASE_URL


def test_remote_postgres_url_without_tls_rejected_safely(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv(
        "DATABASE_URL",
        "postgresql+psycopg://postgres:supersecret99@db.private.supabase.co:5432/postgres",
    )
    monkeypatch.setenv("JWT_SECRET_KEY", "test-only-secret-key-at-least-32-chars")
    monkeypatch.setattr(Settings, "model_config", {**Settings.model_config, "env_file": None})

    with pytest.raises(ConfigurationError) as exc_info:
        load_settings()
    serialized = f"{exc_info.value.message} {json.dumps(exc_info.value.details)}"
    assert "DATABASE_URL" in serialized
    assert "sslmode=require" in serialized
    assert "supersecret99" not in serialized
    assert "db.private.supabase.co" not in serialized
    assert exc_info.value.__cause__ is None


@pytest.mark.parametrize(
    "ssl_query",
    [
        "sslmode=disable",
        "sslmode=allow",
        "sslmode=prefer",
        "sslmode=invalid",
        "sslmode=",
    ],
)
def test_remote_postgres_invalid_or_weak_sslmode_rejected(
    monkeypatch: pytest.MonkeyPatch, ssl_query: str
) -> None:
    monkeypatch.setenv(
        "DATABASE_URL",
        f"postgresql+psycopg://postgres:secret-pw@db.private.supabase.co:5432/postgres?{ssl_query}",
    )
    monkeypatch.setenv("JWT_SECRET_KEY", "test-only-secret-key-at-least-32-chars")
    monkeypatch.setattr(Settings, "model_config", {**Settings.model_config, "env_file": None})

    with pytest.raises(ConfigurationError) as exc_info:
        load_settings()
    assert "DATABASE_URL" in exc_info.value.details["fields"]
    assert "secret-pw" not in exc_info.value.message
    assert "db.private.supabase.co" not in exc_info.value.message


@pytest.mark.parametrize(
    "raw_url",
    [
        "postgresql://postgres:placeholder@localhost:5432/matrix_dev",
        "postgresql+psycopg://postgres:placeholder@127.0.0.1:5432/matrix_dev",
        "postgresql://postgres:placeholder@[::1]:5432/matrix_dev",
    ],
)
def test_local_postgres_urls_supported_without_sslmode(
    monkeypatch: pytest.MonkeyPatch, raw_url: str
) -> None:
    monkeypatch.setenv("DATABASE_URL", raw_url)
    monkeypatch.setenv("JWT_SECRET_KEY", "test-only-secret-key-at-least-32-chars")
    monkeypatch.setattr(Settings, "model_config", {**Settings.model_config, "env_file": None})

    loaded = load_settings()
    assert loaded.DATABASE_URL.startswith("postgresql+psycopg://")


def test_legacy_postgres_scheme_normalized_preserving_encoded_credentials_and_params(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv(
        "DATABASE_URL",
        "postgresql://postgres.proj:p%40ss%23word%2F1@aws-0.pooler.supabase.com:5432/postgres?sslmode=require&application_name=matrix",
    )
    monkeypatch.setenv("JWT_SECRET_KEY", "test-only-secret-key-at-least-32-chars")
    monkeypatch.setattr(Settings, "model_config", {**Settings.model_config, "env_file": None})

    loaded = load_settings()
    assert (
        loaded.DATABASE_URL
        == "postgresql+psycopg://postgres.proj:p%40ss%23word%2F1@aws-0.pooler.supabase.com:5432/postgres?sslmode=require&application_name=matrix"
    )


