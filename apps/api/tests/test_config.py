"""Configuration validation tests."""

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

