"""JWT access token issuance/validation and opaque refresh token hashing."""

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import hashlib
import secrets
from typing import Optional
import uuid

import jwt

from backend.platform.errors.exceptions import AuthenticationError


@dataclass(frozen=True, slots=True)
class AccessTokenClaims:
    """Validated claims extracted from a MatriX JWT access token."""

    user_id: str
    jti: str
    session_id: str
    active_organization_id: Optional[str]
    is_platform_super_admin: bool


class JwtAccessTokenService:
    """Signs and verifies short-lived JWT access tokens."""

    def __init__(
        self,
        *,
        secret_key: str,
        algorithm: str = "HS256",
        issuer: str = "matrix-api",
        audience: str = "matrix-clients",
        expire_minutes: int = 15,
    ) -> None:
        self._secret_key = secret_key
        self._algorithm = algorithm
        self._issuer = issuer
        self._audience = audience
        self._expire_minutes = expire_minutes

    def issue_token(
        self,
        *,
        user_id: str,
        session_id: str,
        active_organization_id: Optional[str] = None,
        is_platform_super_admin: bool = False,
    ) -> str:
        now = datetime.now(timezone.utc)
        payload = {
            "sub": user_id,
            "jti": str(uuid.uuid4()),
            "sid": session_id,
            "iss": self._issuer,
            "aud": self._audience,
            "iat": now,
            "exp": now + timedelta(minutes=self._expire_minutes),
            "org_id": active_organization_id,
            "super_admin": is_platform_super_admin,
        }
        return jwt.encode(payload, self._secret_key, algorithm=self._algorithm)

    def decode_token(self, token: str) -> AccessTokenClaims:
        try:
            payload = jwt.decode(
                token,
                self._secret_key,
                algorithms=[self._algorithm],
                issuer=self._issuer,
                audience=self._audience,
                options={"require": ["sub", "jti", "sid", "exp", "iat", "iss", "aud"]},
            )
        except jwt.ExpiredSignatureError as exc:
            raise AuthenticationError(
                "Access token has expired.",
                code="TOKEN_EXPIRED",
            ) from exc
        except jwt.InvalidTokenError as exc:
            raise AuthenticationError(
                "Access token is invalid.",
                code="INVALID_TOKEN",
            ) from exc

        subject = payload.get("sub")
        jti = payload.get("jti")
        sid = payload.get("sid")
        if (
            not isinstance(subject, str)
            or not subject
            or not isinstance(jti, str)
            or not isinstance(sid, str)
            or not sid
        ):
            raise AuthenticationError(
                "Access token claims are malformed.",
                code="INVALID_TOKEN",
            )
        org_id = payload.get("org_id")
        return AccessTokenClaims(
            user_id=subject,
            jti=jti,
            session_id=sid,
            active_organization_id=org_id if isinstance(org_id, str) and org_id else None,
            is_platform_super_admin=bool(payload.get("super_admin", False)),
        )


def generate_opaque_refresh_token() -> str:
    """Generate a cryptographically secure opaque refresh token."""
    return secrets.token_urlsafe(48)


def hash_refresh_token(raw_token: str) -> str:
    """Hash a refresh token using SHA-256 so raw refresh tokens are never stored."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def generate_csrf_token() -> str:
    """Generate a random double-submit CSRF token for cookie-authenticated clients."""
    return secrets.token_urlsafe(32)
