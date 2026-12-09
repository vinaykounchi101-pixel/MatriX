"""Argon2id password hashing and verification utilities."""

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError

_HASHER = PasswordHasher()
# Pre-computed dummy hash for constant-time mitigation when an email does not exist.
_DUMMY_HASH = _HASHER.hash("matrix-dummy-constant-time-verification-value")


def hash_password(plain_password: str) -> str:
    """Hash a plaintext password using Argon2id."""
    return _HASHER.hash(plain_password)


def verify_password(plain_password: str, password_hash: str) -> bool:
    """Verify a plaintext password against a stored Argon2 hash."""
    try:
        return bool(_HASHER.verify(password_hash, plain_password))
    except (VerifyMismatchError, InvalidHashError):
        return False


def verify_dummy_password(plain_password: str) -> None:
    """Execute a dummy password verification to avoid user-enumeration timing skew."""
    verify_password(plain_password, _DUMMY_HASH)
