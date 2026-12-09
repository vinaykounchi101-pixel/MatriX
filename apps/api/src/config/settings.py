"""Centralized environment-driven configuration and startup validation."""

from functools import lru_cache
from typing import Annotated, Literal, Optional
from urllib.parse import urlparse

from pydantic import Field, ValidationError as PydanticValidationError, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

from backend.platform.errors.exceptions import ConfigurationError

_ALLOWED_POSTGRES_SCHEMES = {"postgresql", "postgresql+psycopg"}
_ALLOWED_LOG_LEVELS = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}
_PLACEHOLDER_SECRET_PREFIX = "REPLACE_WITH_"


class Settings(BaseSettings):
    """Validated runtime settings for the MatriX FastAPI backend."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    APP_NAME: str = Field(default="MatriX API", min_length=1)
    APP_ENV: Literal["development", "staging", "production", "test"] = "development"
    APP_DEBUG: bool = False
    LOG_LEVEL: str = "INFO"
    API_V1_PREFIX: str = "/api/v1"

    CORS_ALLOWED_ORIGINS: Annotated[list[str], NoDecode] = Field(
        default_factory=lambda: ["http://localhost:3000"]
    )

    DATABASE_URL: str = Field(min_length=1)
    DB_POOL_SIZE: int = Field(default=5, ge=1, le=50)
    DB_MAX_OVERFLOW: int = Field(default=10, ge=0, le=100)
    DB_POOL_TIMEOUT: int = Field(default=30, ge=1, le=120)
    DB_CONNECT_TIMEOUT: int = Field(default=3, ge=1, le=30)
    DB_ECHO: bool = False

    # Custom FastAPI authentication configuration (DEC-004)
    JWT_SECRET_KEY: str = Field(min_length=32)
    JWT_ALGORITHM: Literal["HS256"] = "HS256"
    JWT_ISSUER: str = Field(default="matrix-api", min_length=1)
    JWT_AUDIENCE: str = Field(default="matrix-clients", min_length=1)
    ACCESS_TOKEN_EXPIRE_MINUTES: int = Field(default=15, ge=1, le=120)
    REFRESH_TOKEN_EXPIRE_DAYS: int = Field(default=7, ge=1, le=90)
    AUTH_MAX_LOGIN_ATTEMPTS: int = Field(default=5, ge=1, le=20)
    AUTH_LOCKOUT_MINUTES: int = Field(default=15, ge=1, le=1440)
    AUTH_COOKIE_SECURE: bool = False
    AUTH_COOKIE_SAMESITE: Literal["lax", "strict", "none"] = "lax"

    # Future-phase storage placeholders (not used in P0/P1)
    SUPABASE_URL: Optional[str] = None
    SUPABASE_STORAGE_PRIVATE_BUCKET: Optional[str] = None

    @field_validator("LOG_LEVEL")
    @classmethod
    def validate_log_level(cls, value: str) -> str:
        normalized = value.strip().upper()
        if normalized not in _ALLOWED_LOG_LEVELS:
            raise ValueError(
                f"LOG_LEVEL must be one of {sorted(_ALLOWED_LOG_LEVELS)}."
            )
        return normalized

    @field_validator("API_V1_PREFIX")
    @classmethod
    def validate_api_prefix(cls, value: str) -> str:
        cleaned = value.strip().rstrip("/")
        if not cleaned.startswith("/"):
            raise ValueError("API_V1_PREFIX must start with '/'.")
        return cleaned

    @field_validator("CORS_ALLOWED_ORIGINS", mode="before")
    @classmethod
    def parse_cors_origins(cls, value: object) -> list[str]:
        if isinstance(value, str):
            origins = [item.strip().rstrip("/") for item in value.split(",") if item.strip()]
        elif isinstance(value, list):
            origins = [str(item).strip().rstrip("/") for item in value if str(item).strip()]
        else:
            raise ValueError("CORS_ALLOWED_ORIGINS must be a comma-separated string or list.")

        if not origins:
            raise ValueError("CORS_ALLOWED_ORIGINS must contain at least one origin.")
        for origin in origins:
            if origin == "*":
                raise ValueError("Wildcard '*' is not permitted in CORS_ALLOWED_ORIGINS.")
            parsed = urlparse(origin)
            if parsed.scheme not in {"http", "https"} or not parsed.netloc:
                raise ValueError(
                    f"Invalid CORS origin '{origin}'. Expected http(s)://host[:port]."
                )
        return origins

    @field_validator("DATABASE_URL")
    @classmethod
    def validate_database_url(cls, value: str) -> str:
        cleaned = value.strip()
        parsed = urlparse(cleaned)
        if parsed.scheme not in _ALLOWED_POSTGRES_SCHEMES:
            raise ValueError(
                "DATABASE_URL must use a PostgreSQL scheme ('postgresql://' or 'postgresql+psycopg://')."
            )
        if not parsed.hostname:
            raise ValueError("DATABASE_URL must include a database host.")
        return cleaned

    @model_validator(mode="after")
    def validate_security_settings(self) -> "Settings":
        if self.APP_ENV in {"staging", "production"}:
            if self.JWT_SECRET_KEY.startswith(_PLACEHOLDER_SECRET_PREFIX):
                raise ValueError(
                    "JWT_SECRET_KEY must be replaced with a real secret in staging/production."
                )
        if (
            self.AUTH_COOKIE_SAMESITE == "none"
            and not self.AUTH_COOKIE_SECURE
            and self.APP_ENV not in {"staging", "production"}
        ):
            raise ValueError(
                "AUTH_COOKIE_SECURE must be true when AUTH_COOKIE_SAMESITE is 'none'."
            )
        return self


def load_settings() -> Settings:
    """Load and validate application settings, raising a clear error on misconfiguration."""
    try:
        return Settings()
    except PydanticValidationError as exc:
        field_errors: dict[str, str] = {}
        for err in exc.errors():
            loc = ".".join(str(part) for part in err.get("loc", ())) or "settings"
            field_errors[loc] = err.get("msg", "Invalid configuration value.")
        missing_or_invalid = ", ".join(f"{k}: {v}" for k, v in field_errors.items())
        raise ConfigurationError(
            message=f"Backend configuration validation failed ({missing_or_invalid}).",
            details={"fields": field_errors},
        ) from exc


@lru_cache(maxsize=1)
def get_cached_settings() -> Settings:
    """Return cached settings for runtime dependency resolution."""
    return load_settings()

