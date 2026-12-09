"""SQLAlchemy engine, session lifecycle, and PostgreSQL connectivity foundation."""

from collections.abc import Generator
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy import DateTime, Engine, MetaData, create_engine, text
from sqlalchemy.engine import Dialect
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.types import TypeDecorator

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
    echo: bool = False


class DatabaseSessionManager:
    """Manages SQLAlchemy Engine lifecycle and scoped database sessions."""

    def __init__(self, config: DatabaseConfig) -> None:
        self._config = config
        connect_args = (
            {"connect_timeout": config.connect_timeout}
            if config.database_url.startswith("postgresql")
            else {}
        )
        self._engine: Engine = create_engine(
            config.database_url,
            pool_pre_ping=True,
            pool_size=config.pool_size,
            max_overflow=config.max_overflow,
            pool_timeout=config.pool_timeout,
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

