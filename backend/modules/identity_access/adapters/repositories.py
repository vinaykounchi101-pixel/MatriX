"""SQLAlchemy repositories for users and rotating refresh tokens."""

from datetime import datetime
from typing import Optional

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from backend.modules.identity_access.adapters.models import RefreshTokenModel, UserModel
from backend.platform.persistence.database import utc_now


class SqlAlchemyUserRepository:
    """Data-access operations for global User records."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def get_by_id(self, user_id: str) -> Optional[UserModel]:
        return self._session.get(UserModel, user_id)

    def get_by_email(self, email: str) -> Optional[UserModel]:
        normalized = email.strip().lower()
        stmt = select(UserModel).where(UserModel.email == normalized)
        return self._session.scalar(stmt)

    def create(
        self,
        *,
        email: str,
        full_name: str,
        password_hash: str,
        is_platform_super_admin: bool = False,
    ) -> UserModel:
        user = UserModel(
            email=email.strip().lower(),
            full_name=full_name.strip(),
            password_hash=password_hash,
            is_active=True,
            is_platform_super_admin=is_platform_super_admin,
        )
        self._session.add(user)
        self._session.flush()
        return user

    def count_users(self) -> int:
        stmt = select(func.count()).select_from(UserModel)
        return int(self._session.scalar(stmt) or 0)

    def increment_failed_login_attempts(self, user_id: str) -> int:
        """Atomically increment failed login attempts to prevent concurrent lost updates."""
        stmt = (
            update(UserModel)
            .where(UserModel.id == user_id)
            .values(failed_login_attempts=UserModel.failed_login_attempts + 1)
        )
        self._session.execute(stmt)
        self._session.flush()
        refreshed = self.get_by_id(user_id)
        if refreshed is not None:
            self._session.refresh(refreshed)
            return int(refreshed.failed_login_attempts)
        return 0


class SqlAlchemyRefreshTokenRepository:
    """Data-access operations for hashed rotating refresh tokens."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def create(
        self,
        *,
        user_id: str,
        family_id: str,
        token_hash: str,
        expires_at: datetime,
        active_organization_id: Optional[str] = None,
    ) -> RefreshTokenModel:
        record = RefreshTokenModel(
            user_id=user_id,
            family_id=family_id,
            token_hash=token_hash,
            active_organization_id=active_organization_id,
            expires_at=expires_at,
        )
        self._session.add(record)
        self._session.flush()
        return record

    def get_by_hash(self, token_hash: str) -> Optional[RefreshTokenModel]:
        stmt = select(RefreshTokenModel).where(RefreshTokenModel.token_hash == token_hash)
        return self._session.scalar(stmt)

    def claim_for_rotation(self, token_id: str) -> bool:
        """Atomically claim a non-revoked refresh token for single-use rotation."""
        stmt = (
            update(RefreshTokenModel)
            .where(
                RefreshTokenModel.id == token_id,
                RefreshTokenModel.revoked_at.is_(None),
            )
            .values(revoked_at=utc_now())
        )
        result = self._session.execute(stmt)
        self._session.flush()
        return int(result.rowcount or 0) == 1

    def link_replacement(
        self, token_id: str, *, replaced_by_token_id: str
    ) -> None:
        stmt = (
            update(RefreshTokenModel)
            .where(RefreshTokenModel.id == token_id)
            .values(replaced_by_token_id=replaced_by_token_id)
        )
        self._session.execute(stmt)
        self._session.flush()

    def has_active_family(
        self, *, user_id: str, family_id: str, now: datetime
    ) -> bool:
        """Check whether the session family still has at least one active refresh token."""
        stmt = (
            select(func.count())
            .select_from(RefreshTokenModel)
            .where(
                RefreshTokenModel.user_id == user_id,
                RefreshTokenModel.family_id == family_id,
                RefreshTokenModel.revoked_at.is_(None),
                RefreshTokenModel.expires_at > now,
            )
        )
        return int(self._session.scalar(stmt) or 0) > 0

    def mark_rotated(
        self, token: RefreshTokenModel, *, replaced_by_token_id: str
    ) -> None:
        token.revoked_at = utc_now()
        token.replaced_by_token_id = replaced_by_token_id
        self._session.flush()

    def revoke_token(self, token: RefreshTokenModel) -> None:
        if token.revoked_at is None:
            token.revoked_at = utc_now()
            self._session.flush()

    def revoke_family(self, family_id: str) -> None:
        now = utc_now()
        stmt = (
            update(RefreshTokenModel)
            .where(
                RefreshTokenModel.family_id == family_id,
                RefreshTokenModel.revoked_at.is_(None),
            )
            .values(revoked_at=now)
        )
        self._session.execute(stmt)
        self._session.flush()

    def update_active_organization(
        self, token: RefreshTokenModel, *, organization_id: Optional[str]
    ) -> None:
        token.active_organization_id = organization_id
        self._session.flush()
