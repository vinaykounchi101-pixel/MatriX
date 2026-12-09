"""P1 authentication, token rotation, CSRF, brute-force lockout, and revocation tests."""

from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient
import jwt
from sqlalchemy import select

from backend.modules.identity_access.adapters.models import RefreshTokenModel, UserModel
from src.config.settings import Settings


def _register(client: TestClient, email: str, password: str = "StrongPass123!") -> dict:
    res = client.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": "Test User", "password": password},
    )
    assert res.status_code == 201, res.text
    return res.json()


def test_register_login_and_current_user_without_plaintext_secrets(
    client: TestClient, db_session_manager
) -> None:
    user = _register(client, "Alice@Example.com", "StrongPass123!")
    assert user["email"] == "alice@example.com"
    assert user["is_platform_super_admin"] is False

    login_res = client.post(
        "/api/v1/auth/login",
        json={"email": "alice@example.com", "password": "StrongPass123!"},
        headers={"X-Auth-Transport": "bearer"},
    )
    assert login_res.status_code == 200
    payload = login_res.json()
    assert payload["access_token"]
    assert payload["refresh_token"]
    assert "matrix_access_token" not in login_res.cookies

    # Verify DB never stores plaintext password or plaintext refresh token.
    with next(db_session_manager.get_session()) as session:
        db_user = session.scalar(select(UserModel).where(UserModel.id == user["id"]))
        assert db_user is not None
        assert db_user.password_hash != "StrongPass123!"
        assert db_user.password_hash.startswith("$argon2")

        token_row = session.scalar(select(RefreshTokenModel).where(RefreshTokenModel.user_id == user["id"]))
        assert token_row is not None
        assert token_row.token_hash != payload["refresh_token"]
        assert len(token_row.token_hash) == 64

    me_res = client.get(
        "/api/v1/users/me",
        headers={"Authorization": f"Bearer {payload['access_token']}"},
    )
    assert me_res.status_code == 200
    assert me_res.json()["user"]["email"] == "alice@example.com"
    assert me_res.json()["active_organization_id"] is None


def test_duplicate_registration_returns_409(client: TestClient) -> None:
    _register(client, "dup@example.com")
    dup = client.post(
        "/api/v1/auth/register",
        json={"email": "DUP@example.com", "full_name": "Dup", "password": "StrongPass123!"},
    )
    assert dup.status_code == 409
    assert dup.json()["error"]["code"] == "CONFLICT"


def test_invalid_credentials_and_brute_force_lockout(
    client: TestClient, test_settings: Settings
) -> None:
    _register(client, "lockout@example.com", "CorrectPass123!")

    # AUTH_MAX_LOGIN_ATTEMPTS is 3 in test_settings
    for _ in range(test_settings.AUTH_MAX_LOGIN_ATTEMPTS - 1):
        res = client.post(
            "/api/v1/auth/login",
            json={"email": "lockout@example.com", "password": "WrongPassword!"},
        )
        assert res.status_code == 401

    locked = client.post(
        "/api/v1/auth/login",
        json={"email": "lockout@example.com", "password": "WrongPassword!"},
    )
    assert locked.status_code == 429
    assert locked.json()["error"]["code"] == "RATE_LIMITED"

    # Even with the right password, lockout remains active.
    blocked = client.post(
        "/api/v1/auth/login",
        json={"email": "lockout@example.com", "password": "CorrectPass123!"},
    )
    assert blocked.status_code == 429


def test_expired_and_unauthenticated_access_rejected(
    client: TestClient, test_settings: Settings
) -> None:
    assert client.get("/api/v1/users/me").status_code == 401

    user = _register(client, "expired@example.com")
    expired_token = jwt.encode(
        {
            "sub": user["id"],
            "jti": "expired-jti",
            "sid": "expired-sid",
            "iss": test_settings.JWT_ISSUER,
            "aud": test_settings.JWT_AUDIENCE,
            "iat": datetime.now(timezone.utc) - timedelta(hours=2),
            "exp": datetime.now(timezone.utc) - timedelta(hours=1),
            "org_id": None,
            "super_admin": False,
        },
        test_settings.JWT_SECRET_KEY,
        algorithm=test_settings.JWT_ALGORITHM,
    )
    res = client.get(
        "/api/v1/users/me",
        headers={"Authorization": f"Bearer {expired_token}"},
    )
    assert res.status_code == 401
    assert res.json()["error"]["code"] == "TOKEN_EXPIRED"


def test_refresh_token_rotation_and_reuse_revokes_family(client: TestClient) -> None:
    _register(client, "rotate@example.com", "StrongPass123!")
    login_res = client.post(
        "/api/v1/auth/login",
        json={"email": "rotate@example.com", "password": "StrongPass123!"},
        headers={"X-Auth-Transport": "bearer"},
    )
    token1 = login_res.json()["refresh_token"]

    # Clear cookies so explicit Bearer/JSON refresh path is tested.
    client.cookies.clear()
    refresh1 = client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": token1},
        headers={"X-Auth-Transport": "bearer"},
    )
    assert refresh1.status_code == 200
    token2 = refresh1.json()["refresh_token"]
    assert token2 != token1

    # Reusing token1 must fail and revoke the entire family (including token2).
    client.cookies.clear()
    reused = client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": token1},
        headers={"X-Auth-Transport": "bearer"},
    )
    assert reused.status_code == 401
    assert reused.json()["error"]["code"] == "REFRESH_TOKEN_REUSED"

    client.cookies.clear()
    post_revocation = client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": token2},
        headers={"X-Auth-Transport": "bearer"},
    )
    assert post_revocation.status_code == 401


def test_invalid_refresh_token_rejected(client: TestClient) -> None:
    res = client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": "completely-invalid-refresh-token-value"},
    )
    assert res.status_code == 401
    assert res.json()["error"]["code"] == "INVALID_REFRESH_TOKEN"


def test_cookie_csrf_origin_and_logout_revocation(client: TestClient) -> None:
    _register(client, "cookie@example.com", "StrongPass123!")
    login_res = client.post(
        "/api/v1/auth/login",
        json={"email": "cookie@example.com", "password": "StrongPass123!"},
        headers={"Origin": "http://localhost:3000"},
    )
    assert login_res.status_code == 200
    assert "access_token" not in login_res.json()
    assert "refresh_token" not in login_res.json()
    csrf = client.cookies.get("matrix_csrf_token")
    assert csrf

    # Cookie-authenticated POST without X-CSRF-Token must fail closed.
    missing_csrf = client.post(
        "/api/v1/organizations",
        json={"name": "Acme", "industry_key": "services"},
        headers={"Origin": "http://localhost:3000"},
    )
    assert missing_csrf.status_code == 403
    assert missing_csrf.json()["error"]["code"] == "CSRF_VALIDATION_FAILED"

    # Foreign Origin must fail closed.
    bad_origin = client.post(
        "/api/v1/organizations",
        json={"name": "Acme", "industry_key": "services"},
        headers={"Origin": "https://evil.example", "X-CSRF-Token": csrf},
    )
    assert bad_origin.status_code == 403
    assert bad_origin.json()["error"]["code"] == "CSRF_ORIGIN_DENIED"

    # Valid CSRF + Origin succeeds.
    created = client.post(
        "/api/v1/organizations",
        json={"name": "Acme", "industry_key": "services"},
        headers={"Origin": "http://localhost:3000", "X-CSRF-Token": csrf},
    )
    assert created.status_code == 201

    # Cookie-based refresh works without returning raw tokens to browser JS.
    refreshed = client.post(
        "/api/v1/auth/refresh",
        headers={"Origin": "http://localhost:3000", "X-CSRF-Token": csrf},
    )
    assert refreshed.status_code == 200
    assert "access_token" not in refreshed.json()
    assert "refresh_token" not in refreshed.json()
    csrf = client.cookies.get("matrix_csrf_token")
    assert csrf

    # Logout with valid CSRF revokes refresh family and clears cookies.
    logout_res = client.post(
        "/api/v1/auth/logout",
        headers={"Origin": "http://localhost:3000", "X-CSRF-Token": csrf},
    )
    assert logout_res.status_code == 200
    assert client.get("/api/v1/users/me").status_code == 401
