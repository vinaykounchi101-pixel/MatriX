"""SQLAlchemy engine, session lifecycle, and PostgreSQL connectivity foundation."""

from collections.abc import Generator
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Optional
from urllib.parse import parse_qs, urlparse

from sqlalchemy import DateTime, Engine, MetaData, create_engine, text
from sqlalchemy.engine import Dialect
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.types import TypeDecorator

from backend.platform.errors.exceptions import ConfigurationError

_ALLOWED_POSTGRES_SCHEMES = {"postgresql", "postgresql+psycopg"}
_VALID_POSTGRES_SSLMODES = {"disable", "allow", "prefer", "require", "verify-ca", "verify-full"}
_REQUIRED_REMOTE_SSLMODES = {"require", "verify-ca", "verify-full"}
_LOCAL_POSTGRES_HOSTS = {"localhost", "127.0.0.1", "::1"}


def validate_and_normalize_postgres_url(
    raw_url: str,
    *,
    require_remote_tls: bool = True,
) -> str:
    """Validate PostgreSQL URL, enforce TLS for remote hosts, and standardize driver prefix.

    Preserves percent-encoded credentials, host, path, and query parameters verbatim without
    reconstructing the URL or exposing sensitive parts in validation error messages.
    """
    cleaned = raw_url.strip()
    parsed = urlparse(cleaned)
    scheme = parsed.scheme.lower()
    if scheme not in _ALLOWED_POSTGRES_SCHEMES:
        raise ValueError(
            "DATABASE_URL must use a PostgreSQL scheme ('postgresql://' or 'postgresql+psycopg://')."
        )
    if not parsed.hostname:
        raise ValueError("DATABASE_URL must include a database host.")

    query_params = parse_qs(parsed.query, keep_blank_values=True)
    sslmode_values = query_params.get("sslmode")
    sslmode: Optional[str] = None
    if sslmode_values is not None:
        if len(sslmode_values) != 1 or not sslmode_values[0].strip():
            raise ValueError(
                "DATABASE_URL sslmode must be a single valid value: allow, disable, prefer, require, verify-ca, verify-full."
            )
        sslmode = sslmode_values[0].strip().lower()
        if sslmode not in _VALID_POSTGRES_SSLMODES:
            raise ValueError(
                "DATABASE_URL sslmode must be one of: allow, disable, prefer, require, verify-ca, verify-full."
            )

    host = parsed.hostname.lower()
    if require_remote_tls and host not in _LOCAL_POSTGRES_HOSTS:
        if sslmode not in _REQUIRED_REMOTE_SSLMODES:
            raise ValueError(
                "Remote PostgreSQL connections require TLS (set sslmode=require, sslmode=verify-ca, or sslmode=verify-full)."
            )

    _, sep, remainder = cleaned.partition("://")
    if not sep:
        raise ValueError(
            "DATABASE_URL must use a PostgreSQL scheme ('postgresql://' or 'postgresql+psycopg://')."
        )
    return f"postgresql+psycopg://{remainder}"

NAMING_CONVENTION: dict[str, str] = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    """Shared SQLAlchemy declarative base for future domain tables and Alembic metadata."""

    metadata = MetaData(naming_convention=NAMING_CONVENTION)


def utc_now() -> datetime:
    """Return current timezone-aware UTC timestamp."""
    return datetime.now(timezone.utc)


class UTCDateTime(TypeDecorator[datetime]):
    """Ensures timestamps are persisted as UTC and always returned timezone-aware."""

    impl = DateTime(timezone=True)
    cache_ok = True

    def process_bind_param(
        self, value: Optional[datetime], dialect: Dialect
    ) -> Optional[datetime]:
        if value is None:
            return None
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)

    def process_result_value(
        self, value: Optional[datetime], dialect: Dialect
    ) -> Optional[datetime]:
        if value is None:
            return None
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)


@dataclass(frozen=True, slots=True)
class DatabaseConfig:
    """Connection and pool settings for Supabase PostgreSQL."""

    database_url: str
    pool_size: int = 5
    max_overflow: int = 10
    pool_timeout: int = 30
    connect_timeout: int = 3
    pool_recycle: int = 1800
    echo: bool = False


class DatabaseSessionManager:
    """Manages SQLAlchemy Engine lifecycle and scoped database sessions."""

    def __init__(self, config: DatabaseConfig) -> None:
        self._config = config
        is_postgres = config.database_url.strip().lower().startswith("postgresql")
        effective_url = config.database_url
        if is_postgres:
            try:
                effective_url = validate_and_normalize_postgres_url(config.database_url)
            except ValueError as exc:
                raise ConfigurationError(
                    message=f"Database configuration validation failed ({exc}).",
                    details={"fields": {"DATABASE_URL": str(exc)}},
                ) from exc

        connect_args = (
            {"connect_timeout": config.connect_timeout} if is_postgres else {}
        )
        self._engine: Engine = create_engine(
            effective_url,
            pool_pre_ping=True,
            pool_size=config.pool_size,
            max_overflow=config.max_overflow,
            pool_timeout=config.pool_timeout,
            pool_recycle=config.pool_recycle,
            connect_args=connect_args,
            echo=config.echo,
        )
        self._session_factory = sessionmaker(
            bind=self._engine,
            autocommit=False,
            autoflush=False,
            expire_on_commit=False,
        )

    @property
    def engine(self) -> Engine:
        return self._engine

    def get_session(self) -> Generator[Session, None, None]:
        """Yield a managed SQLAlchemy session and guarantee closure."""
        session = self._session_factory()
        try:
            yield session
        finally:
            session.close()

    def ping(self) -> tuple[bool, Optional[str]]:
        """Execute a lightweight connectivity check without exposing connection secrets."""
        try:
            with self._engine.connect() as connection:
                connection.execute(text("SELECT 1"))
            return True, None
        except SQLAlchemyError as exc:
            return False, exc.__class__.__name__

    def dispose(self) -> None:
        """Dispose all pooled database connections on application shutdown."""
        self._engine.dispose()


def create_session_manager(config: DatabaseConfig) -> DatabaseSessionManager:
    """Factory helper to build a DatabaseSessionManager from validated config."""
    return DatabaseSessionManager(config)

