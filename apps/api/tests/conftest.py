"""Pytest configuration and shared fixtures for MatriX P0 & P1 API tests."""

from collections.abc import Generator
from pathlib import Path
import sys
from typing import Optional

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine, event, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

API_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = Path(__file__).resolve().parents[2]
for path in (str(REPO_ROOT), str(API_ROOT), str(API_ROOT / "src")):
    if path not in sys.path:
        sys.path.insert(0, path)

from backend.platform.persistence import models as _models  # noqa: E402, F401
from backend.platform.persistence.database import Base  # noqa: E402
from src.config.settings import Settings  # noqa: E402
from src.entrypoint.app_factory import create_app  # noqa: E402

TEST_JWT_SECRET = "matrix-test-only-signing-key-32-chars-min"


class SqliteTestSessionManager:
    """Isolated in-memory SQLite session manager with foreign keys enforced."""

    def __init__(self) -> None:
        self._engine = create_engine(
            "sqlite+pysqlite:///:memory:",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )

        @event.listens_for(self._engine, "connect")
        def _set_sqlite_pragma(dbapi_connection, _connection_record) -> None:
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

        Base.metadata.create_all(self._engine)
        self._session_factory = sessionmaker(
            bind=self._engine,
            autocommit=False,
            autoflush=False,
            expire_on_commit=False,
        )

    @property
    def engine(self):
        return self._engine

    def get_session(self) -> Generator[Session, None, None]:
        session = self._session_factory()
        try:
            yield session
        finally:
            session.close()

    def ping(self) -> tuple[bool, Optional[str]]:
        try:
            with self._engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            return True, None
        except SQLAlchemyError as exc:
            return False, exc.__class__.__name__

    def dispose(self) -> None:
        self._engine.dispose()


@pytest.fixture
def test_settings() -> Settings:
    """Return isolated Settings without reading any external .env secrets."""
    return Settings(
        _env_file=None,
        APP_NAME="MatriX API Test",
        APP_ENV="test",
        APP_DEBUG=False,
        LOG_LEVEL="INFO",
        API_V1_PREFIX="/api/v1",
        CORS_ALLOWED_ORIGINS=["http://localhost:3000"],
        DATABASE_URL="postgresql+psycopg://postgres:test-only-placeholder@127.0.0.1:5432/matrix_test",
        JWT_SECRET_KEY=TEST_JWT_SECRET,
        AUTH_MAX_LOGIN_ATTEMPTS=3,
        AUTH_LOCKOUT_MINUTES=15,
    )


@pytest.fixture
def db_session_manager() -> Generator[SqliteTestSessionManager, None, None]:
    """Provide an isolated SQLite database per test with FK enforcement."""
    manager = SqliteTestSessionManager()
    try:
        yield manager
    finally:
        manager.dispose()


@pytest.fixture
def p1_app(test_settings: Settings, db_session_manager: SqliteTestSessionManager):
    """FastAPI app wired to the isolated SQLite test database."""
    app = create_app(settings=test_settings, init_db=False)
    app.state.db_session_manager = db_session_manager
    return app


@pytest.fixture
def client(p1_app) -> Generator[TestClient, None, None]:
    with TestClient(p1_app) as test_client:
        yield test_client

