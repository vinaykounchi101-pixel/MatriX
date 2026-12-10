"""Alembic environment script reading configuration through centralized MatriX settings."""

from logging.config import fileConfig
from pathlib import Path
import sys
from typing import Optional

from alembic import context
from sqlalchemy import engine_from_config, pool

# Ensure repository and API roots are importable regardless of working directory.
REPO_ROOT = Path(__file__).resolve().parents[2]
API_ROOT = REPO_ROOT / "apps" / "api"
for path in (str(REPO_ROOT), str(API_ROOT), str(API_ROOT / "src")):
    if path not in sys.path:
        sys.path.insert(0, path)

from backend.platform.errors.exceptions import ConfigurationError  # noqa: E402
from backend.platform.persistence import models as _models  # noqa: E402, F401
from backend.platform.persistence.database import (  # noqa: E402
    Base,
    validate_and_normalize_postgres_url,
)
from src.config.settings import load_settings  # noqa: E402

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata

_OFFLINE_FALLBACK_URL = "postgresql+psycopg://localhost/matrix"


def _resolve_database_url(*, allow_offline_fallback: bool = False) -> str:
    configured_url: Optional[str] = config.get_main_option("sqlalchemy.url")
    if configured_url:
        try:
            return validate_and_normalize_postgres_url(configured_url)
        except ValueError as exc:
            raise ConfigurationError(
                message=f"Alembic database URL validation failed ({exc}).",
                details={"fields": {"DATABASE_URL": str(exc)}},
            ) from exc

    try:
        return load_settings().DATABASE_URL
    except ConfigurationError:
        if allow_offline_fallback:
            return _OFFLINE_FALLBACK_URL
        raise


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode (generates SQL without live DB connection)."""
    url = _resolve_database_url(allow_offline_fallback=True)
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode against configured Supabase PostgreSQL."""
    section = config.get_section(config.config_ini_section, {})
    section["sqlalchemy.url"] = _resolve_database_url()
    connectable = engine_from_config(
        section,
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True,
        )
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()

