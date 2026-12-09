"""Secure CLI provisioning for MatriX Platform Super Admin.

Never hardcodes credentials, never reads .env silently without explicit configuration,
and never exposes passwords in logs or stdout.
"""

import argparse
from getpass import getpass
import os
from pathlib import Path
import sys
import uuid

REPO_ROOT = Path(__file__).resolve().parents[4]
API_ROOT = REPO_ROOT / "apps" / "api"
for path in (str(REPO_ROOT), str(API_ROOT), str(API_ROOT / "src")):
    if path not in sys.path:
        sys.path.insert(0, path)

from backend.modules.audit.adapters.audit_repository import (  # noqa: E402
    SqlAlchemyAuditRepository,
)
from backend.modules.identity_access.adapters.repositories import (  # noqa: E402
    SqlAlchemyUserRepository,
)
from backend.modules.identity_access.domain.password import hash_password  # noqa: E402
from backend.platform.persistence.database import (  # noqa: E402
    DatabaseConfig,
    create_session_manager,
)
from src.config.settings import load_settings  # noqa: E402


def provision_super_admin(
    *,
    session_manager_factory=create_session_manager,
    database_url: str,
    email: str,
    full_name: str,
    password: str,
) -> str:
    """Create or promote a Platform Super Admin user in an explicit transaction."""
    if len(password) < 12:
        raise ValueError("Super Admin password must be at least 12 characters.")

    manager = session_manager_factory(DatabaseConfig(database_url=database_url))
    try:
        session = next(manager.get_session())
        try:
            users = SqlAlchemyUserRepository(session)
            audit = SqlAlchemyAuditRepository(session)
            existing = users.get_by_email(email)
            if existing is not None:
                existing.is_platform_super_admin = True
                existing.is_active = True
                existing.password_hash = hash_password(password)
                user = existing
                action = "platform.super_admin.updated"
            else:
                user = users.create(
                    email=email,
                    full_name=full_name,
                    password_hash=hash_password(password),
                    is_platform_super_admin=True,
                )
                action = "platform.super_admin.created"

            audit.record(
                event_type=action,
                outcome="success",
                actor_user_id=user.id,
                target_type="user",
                target_id=user.id,
                correlation_id=f"cli-{uuid.uuid4()}",
            )
            session.commit()
            return user.id
        finally:
            session.close()
    finally:
        manager.dispose()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Provision a MatriX Platform Super Admin securely via CLI."
    )
    parser.add_argument("--email", required=True, help="Super Admin email address.")
    parser.add_argument("--full-name", required=True, help="Super Admin display name.")
    parser.add_argument(
        "--password-env",
        default=None,
        help="Optional environment variable name holding the password (otherwise prompted securely).",
    )
    args = parser.parse_args(argv)

    if args.password_env:
        password = os.environ.get(args.password_env, "")
        if not password:
            print(
                f"Environment variable '{args.password_env}' is empty or unset.",
                file=sys.stderr,
            )
            return 1
    else:
        password = getpass("Enter Super Admin password (min 12 chars): ")
        confirm = getpass("Confirm Super Admin password: ")
        if password != confirm:
            print("Passwords do not match.", file=sys.stderr)
            return 1

    settings = load_settings()
    user_id = provision_super_admin(
        database_url=settings.DATABASE_URL,
        email=args.email,
        full_name=args.full_name,
        password=password,
    )
    print(f"Platform Super Admin provisioned successfully (user_id={user_id}).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
