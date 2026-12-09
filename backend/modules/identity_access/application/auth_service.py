"""Application service for custom FastAPI authentication and session lifecycle."""

from dataclasses import dataclass
from datetime import timedelta
from typing import Optional
import uuid

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.modules.audit.adapters.audit_repository import SqlAlchemyAuditRepository
from backend.modules.identity_access.adapters.models import UserModel
from backend.modules.identity_access.adapters.repositories import (
    SqlAlchemyRefreshTokenRepository,
    SqlAlchemyUserRepository,
)
from backend.modules.identity_access.domain.password import (
    hash_password,
    verify_dummy_password,
    verify_password,
)
from backend.modules.identity_access.domain.tokens import (
    JwtAccessTokenService,
    generate_csrf_token,
    generate_opaque_refresh_token,
    hash_refresh_token,
)
from backend.modules.organization.adapters.models import (
    OrganizationMembershipModel,
    OrganizationModel,
)
from backend.modules.organization.adapters.repositories import (
    SqlAlchemyOrganizationRepository,
)
from backend.platform.authorization import permissions_for_role
from backend.platform.errors.exceptions import (
    AuthenticationError,
    ConflictError,
    RateLimitedError,
)
from backend.platform.persistence.database import utc_now


@dataclass(frozen=True, slots=True)
class AuthTokensResult:
    user: UserModel
    access_token: str
    refresh_token: str
    csrf_token: str
    active_organization_id: Optional[str]


@dataclass(frozen=True, slots=True)
class MembershipSummary:
    membership: OrganizationMembershipModel
    organization: OrganizationModel
    permissions: frozenset[str]


@dataclass(frozen=True, slots=True)
class CurrentUserProfileResult:
    user: UserModel
    memberships: list[MembershipSummary]
    active_organization_id: Optional[str]
    active_role_code: Optional[str]
    active_permissions: frozenset[str]


class AuthService:
    """Orchestrates registration, login, rotating refresh tokens, logout, and /users/me."""

    def __init__(
        self,
        session: Session,
        *,
        token_service: JwtAccessTokenService,
        refresh_expire_days: int = 7,
        max_login_attempts: int = 5,
        lockout_minutes: int = 15,
    ) -> None:
        self._session = session
        self._users = SqlAlchemyUserRepository(session)
        self._refresh_tokens = SqlAlchemyRefreshTokenRepository(session)
        self._orgs = SqlAlchemyOrganizationRepository(session)
        self._audit = SqlAlchemyAuditRepository(session)
        self._token_service = token_service
        self._refresh_expire_days = refresh_expire_days
        self._max_login_attempts = max_login_attempts
        self._lockout_minutes = lockout_minutes

    def register_user(
        self,
        *,
        email: str,
        full_name: str,
        password: str,
        correlation_id: str,
    ) -> UserModel:
        existing = self._users.get_by_email(email)
        if existing is not None:
            self._audit.record(
                event_type="auth.register",
                outcome="denied",
                correlation_id=correlation_id,
                metadata={"reason": "duplicate_email"},
            )
            self._session.commit()
            raise ConflictError("An account with this email already exists.")

        try:
            user = self._users.create(
                email=email,
                full_name=full_name,
                password_hash=hash_password(password),
                is_platform_super_admin=False,
            )
            self._audit.record(
                event_type="auth.register",
                outcome="success",
                actor_user_id=user.id,
                target_type="user",
                target_id=user.id,
                correlation_id=correlation_id,
            )
            self._session.commit()
            return user
        except IntegrityError as exc:
            self._session.rollback()
            raise ConflictError("An account with this email already exists.") from exc

    def login(
        self,
        *,
        email: str,
        password: str,
        correlation_id: str,
    ) -> AuthTokensResult:
        now = utc_now()
        user = self._users.get_by_email(email)
        if user is None:
            verify_dummy_password(password)
            self._audit.record(
                event_type="auth.login",
                outcome="failure",
                correlation_id=correlation_id,
                metadata={"reason": "invalid_credentials"},
            )
            self._session.commit()
            raise AuthenticationError(
                "Invalid email or password.", code="INVALID_CREDENTIALS"
            )

        if not user.is_active:
            self._audit.record(
                event_type="auth.login",
                outcome="denied",
                actor_user_id=user.id,
                target_type="user",
                target_id=user.id,
                correlation_id=correlation_id,
                metadata={"reason": "account_inactive"},
            )
            self._session.commit()
            raise AuthenticationError(
                "Account is inactive.", code="ACCOUNT_INACTIVE"
            )

        if user.locked_until is not None and user.locked_until > now:
            self._audit.record(
                event_type="auth.login",
                outcome="denied",
                actor_user_id=user.id,
                target_type="user",
                target_id=user.id,
                correlation_id=correlation_id,
                metadata={"reason": "account_locked"},
            )
            self._session.commit()
            raise RateLimitedError(
                "Too many failed login attempts. Account temporarily locked."
            )

        if not verify_password(password, user.password_hash):
            attempts = self._users.increment_failed_login_attempts(user.id)
            if attempts >= self._max_login_attempts:
                user.locked_until = now + timedelta(minutes=self._lockout_minutes)
            self._audit.record(
                event_type="auth.login",
                outcome="failure",
                actor_user_id=user.id,
                target_type="user",
                target_id=user.id,
                correlation_id=correlation_id,
                metadata={"failed_attempts": attempts},
            )
            self._session.commit()
            if user.locked_until is not None and user.locked_until > now:
                raise RateLimitedError(
                    "Too many failed login attempts. Account temporarily locked."
                )
            raise AuthenticationError(
                "Invalid email or password.", code="INVALID_CREDENTIALS"
            )

        user.failed_login_attempts = 0
        user.locked_until = None

        memberships = self._orgs.list_active_for_user(user.id)
        active_org_id = memberships[0][0].id if memberships else None

        raw_refresh = generate_opaque_refresh_token()
        family_id = str(uuid.uuid4())
        self._refresh_tokens.create(
            user_id=user.id,
            family_id=family_id,
            token_hash=hash_refresh_token(raw_refresh),
            expires_at=now + timedelta(days=self._refresh_expire_days),
            active_organization_id=active_org_id,
        )
        access_token = self._token_service.issue_token(
            user_id=user.id,
            session_id=family_id,
            active_organization_id=active_org_id,
            is_platform_super_admin=user.is_platform_super_admin,
        )
        self._audit.record(
            event_type="auth.login",
            outcome="success",
            actor_user_id=user.id,
            organization_id=active_org_id,
            target_type="user",
            target_id=user.id,
            correlation_id=correlation_id,
        )
        self._session.commit()

        return AuthTokensResult(
            user=user,
            access_token=access_token,
            refresh_token=raw_refresh,
            csrf_token=generate_csrf_token(),
            active_organization_id=active_org_id,
        )

    def refresh_session(
        self,
        *,
        raw_refresh_token: str,
        correlation_id: str,
    ) -> AuthTokensResult:
        now = utc_now()
        token_hash = hash_refresh_token(raw_refresh_token)
        existing = self._refresh_tokens.get_by_hash(token_hash)

        if existing is None:
            raise AuthenticationError(
                "Refresh token is invalid.", code="INVALID_REFRESH_TOKEN"
            )

        if existing.revoked_at is not None:
            # Refresh token reuse detected: revoke the entire token family immediately.
            self._refresh_tokens.revoke_family(existing.family_id)
            self._audit.record(
                event_type="auth.refresh.reuse_detected",
                outcome="denied",
                actor_user_id=existing.user_id,
                organization_id=existing.active_organization_id,
                target_type="refresh_token_family",
                target_id=existing.family_id,
                correlation_id=correlation_id,
            )
            self._session.commit()
            raise AuthenticationError(
                "Refresh token reuse detected; session revoked.",
                code="REFRESH_TOKEN_REUSED",
            )

        if existing.expires_at <= now:
            self._refresh_tokens.revoke_token(existing)
            self._session.commit()
            raise AuthenticationError(
                "Refresh token has expired.", code="REFRESH_TOKEN_EXPIRED"
            )

        user = self._users.get_by_id(existing.user_id)
        if user is None or not user.is_active:
            self._refresh_tokens.revoke_family(existing.family_id)
            self._session.commit()
            raise AuthenticationError(
                "User account is inactive or unavailable.", code="ACCOUNT_INACTIVE"
            )

        active_org_id: Optional[str] = None
        if existing.active_organization_id is not None:
            valid = self._orgs.get_active_membership_for_user(
                organization_id=existing.active_organization_id,
                user_id=user.id,
            )
            if valid is not None:
                active_org_id = existing.active_organization_id

        if active_org_id is None:
            memberships = self._orgs.list_active_for_user(user.id)
            active_org_id = memberships[0][0].id if memberships else None

        if not self._refresh_tokens.claim_for_rotation(existing.id):
            # Concurrent refresh race or reuse detected: revoke entire family.
            self._refresh_tokens.revoke_family(existing.family_id)
            self._audit.record(
                event_type="auth.refresh.reuse_detected",
                outcome="denied",
                actor_user_id=existing.user_id,
                organization_id=existing.active_organization_id,
                target_type="refresh_token_family",
                target_id=existing.family_id,
                correlation_id=correlation_id,
            )
            self._session.commit()
            raise AuthenticationError(
                "Refresh token reuse detected; session revoked.",
                code="REFRESH_TOKEN_REUSED",
            )

        new_raw_refresh = generate_opaque_refresh_token()
        new_record = self._refresh_tokens.create(
            user_id=user.id,
            family_id=existing.family_id,
            token_hash=hash_refresh_token(new_raw_refresh),
            expires_at=now + timedelta(days=self._refresh_expire_days),
            active_organization_id=active_org_id,
        )
        self._refresh_tokens.link_replacement(
            existing.id, replaced_by_token_id=new_record.id
        )

        access_token = self._token_service.issue_token(
            user_id=user.id,
            session_id=existing.family_id,
            active_organization_id=active_org_id,
            is_platform_super_admin=user.is_platform_super_admin,
        )
        self._audit.record(
            event_type="auth.refresh",
            outcome="success",
            actor_user_id=user.id,
            organization_id=active_org_id,
            target_type="refresh_token",
            target_id=new_record.id,
            correlation_id=correlation_id,
        )
        self._session.commit()

        return AuthTokensResult(
            user=user,
            access_token=access_token,
            refresh_token=new_raw_refresh,
            csrf_token=generate_csrf_token(),
            active_organization_id=active_org_id,
        )

    def logout(
        self,
        *,
        raw_refresh_token: Optional[str],
        actor_user_id: Optional[str],
        session_id: Optional[str] = None,
        correlation_id: str,
    ) -> None:
        if raw_refresh_token:
            record = self._refresh_tokens.get_by_hash(
                hash_refresh_token(raw_refresh_token)
            )
            if record is not None:
                self._refresh_tokens.revoke_family(record.family_id)
                actor_user_id = actor_user_id or record.user_id
        elif session_id:
            self._refresh_tokens.revoke_family(session_id)

        self._audit.record(
            event_type="auth.logout",
            outcome="success",
            actor_user_id=actor_user_id,
            correlation_id=correlation_id,
        )
        self._session.commit()

    def get_current_user_profile(
        self,
        *,
        user: UserModel,
        requested_organization_id: Optional[str],
    ) -> CurrentUserProfileResult:
        raw_memberships = self._orgs.list_active_for_user(user.id)
        summaries = [
            MembershipSummary(
                membership=membership,
                organization=org,
                permissions=permissions_for_role(membership.role_code),
            )
            for org, membership in raw_memberships
        ]

        active_summary: Optional[MembershipSummary] = None
        if requested_organization_id:
            for item in summaries:
                if item.organization.id == requested_organization_id:
                    active_summary = item
                    break
        elif summaries:
            active_summary = summaries[0]

        return CurrentUserProfileResult(
            user=user,
            memberships=summaries,
            active_organization_id=(
                active_summary.organization.id if active_summary else None
            ),
            active_role_code=(
                active_summary.membership.role_code if active_summary else None
            ),
            active_permissions=(
                active_summary.permissions if active_summary else frozenset()
            ),
        )
