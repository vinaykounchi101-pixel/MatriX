"""Adversarial P1.1 security hardening, audit integrity, and race tests."""

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import select

from backend.modules.audit.adapters.audit_repository import SqlAlchemyAuditRepository
from backend.modules.audit.adapters.models import AuditEventModel
from backend.modules.identity_access.adapters.models import UserModel
from backend.modules.identity_access.application.auth_service import AuthService
from backend.modules.identity_access.domain.tokens import JwtAccessTokenService
from backend.modules.organization.adapters.models import OrganizationModel
from src.config.settings import Settings


def _register_and_bearer_login(client: TestClient, email: str) -> tuple[str, str, str]:
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": email.split("@")[0], "password": "StrongPass123!"},
    )
    assert reg.status_code == 201
    login = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "StrongPass123!"},
        headers={"X-Auth-Transport": "bearer"},
    )
    assert login.status_code == 200
    body = login.json()
    return reg.json()["id"], body["access_token"], body["refresh_token"]


def test_browser_origin_blocks_bearer_token_leak_in_json(client: TestClient) -> None:
    client.post(
        "/api/v1/auth/register",
        json={"email": "browser@example.com", "full_name": "Browser", "password": "StrongPass123!"},
    )
    # Even if X-Auth-Transport: bearer is injected alongside a browser Origin header,
    # tokens MUST NOT be returned in JSON response body.
    res = client.post(
        "/api/v1/auth/login",
        json={"email": "browser@example.com", "password": "StrongPass123!"},
        headers={"Origin": "http://localhost:3000", "X-Auth-Transport": "bearer"},
    )
    assert res.status_code == 200
    assert "access_token" not in res.json()
    assert "refresh_token" not in res.json()
    csrf = client.cookies.get("matrix_csrf_token")
    assert csrf

    org = client.post(
        "/api/v1/organizations",
        json={"name": "Cookie Org", "industry_key": "general"},
        headers={"Origin": "http://localhost:3000", "X-CSRF-Token": csrf},
    )
    assert org.status_code == 201

    switched = client.post(
        "/api/v1/organizations/switch",
        json={"organization_id": org.json()["id"]},
        headers={"Origin": "http://localhost:3000", "X-CSRF-Token": csrf},
    )
    assert switched.status_code == 200
    assert "access_token" not in switched.json()


def test_logout_and_reuse_immediately_revoke_active_access_tokens(
    client: TestClient,
) -> None:
    _, access1, _ = _register_and_bearer_login(client, "revoke1@example.com")
    assert (
        client.get("/api/v1/users/me", headers={"Authorization": f"Bearer {access1}"}).status_code
        == 200
    )

    # Bearer logout without refresh_token in body still revokes session family immediately.
    logout_res = client.post(
        "/api/v1/auth/logout",
        headers={"Authorization": f"Bearer {access1}"},
    )
    assert logout_res.status_code == 200

    after = client.get("/api/v1/users/me", headers={"Authorization": f"Bearer {access1}"})
    assert after.status_code == 401
    assert after.json()["error"]["code"] == "TOKEN_REVOKED"

    # Reuse detection also immediately revokes active access tokens in that family.
    _, access2, refresh2 = _register_and_bearer_login(client, "revoke2@example.com")
    r1 = client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": refresh2},
        headers={"X-Auth-Transport": "bearer"},
    )
    assert r1.status_code == 200
    access2_new = r1.json()["access_token"]

    reuse = client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": refresh2},
        headers={"X-Auth-Transport": "bearer"},
    )
    assert reuse.status_code == 401
    assert (
        client.get("/api/v1/users/me", headers={"Authorization": f"Bearer {access2_new}"}).status_code
        == 401
    )
    assert (
        client.get("/api/v1/users/me", headers={"Authorization": f"Bearer {access2}"}).status_code
        == 401
    )


def test_deactivated_user_and_suspended_org_fail_closed(
    client: TestClient, db_session_manager
) -> None:
    user_id, access, _ = _register_and_bearer_login(client, "suspendorg@example.com")
    org = client.post(
        "/api/v1/organizations",
        json={"name": "Suspended Corp", "industry_key": "retail"},
        headers={"Authorization": f"Bearer {access}"},
    )
    assert org.status_code == 201
    org_id = org.json()["id"]

    # Suspend organization in DB and confirm access + switching fail closed.
    with next(db_session_manager.get_session()) as session:
        db_org = session.get(OrganizationModel, org_id)
        assert db_org is not None
        db_org.status = "suspended"
        session.commit()

    assert (
        client.get(
            f"/api/v1/organizations/{org_id}",
            headers={"Authorization": f"Bearer {access}"},
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/api/v1/organizations/switch",
            json={"organization_id": org_id},
            headers={"Authorization": f"Bearer {access}"},
        ).status_code
        == 403
    )

    # Deactivate user and confirm immediate 401 ACCOUNT_INACTIVE.
    with next(db_session_manager.get_session()) as session:
        db_user = session.get(UserModel, user_id)
        assert db_user is not None
        db_user.is_active = False
        session.commit()

    me_res = client.get("/api/v1/users/me", headers={"Authorization": f"Bearer {access}"})
    assert me_res.status_code == 401
    assert me_res.json()["error"]["code"] == "ACCOUNT_INACTIVE"


def test_owner_transfer_updates_organization_owner_user_id(
    client: TestClient, db_session_manager
) -> None:
    _, owner_a_tok, _ = _register_and_bearer_login(client, "orig-owner@example.com")
    owner_b_id, _, _ = _register_and_bearer_login(client, "next-owner@example.com")

    org = client.post(
        "/api/v1/organizations",
        json={"name": "Transfer Org", "industry_key": "services"},
        headers={"Authorization": f"Bearer {owner_a_tok}"},
    )
    org_id = org.json()["id"]

    added = client.post(
        f"/api/v1/organizations/{org_id}/members",
        json={"email": "next-owner@example.com", "role_code": "owner"},
        headers={"Authorization": f"Bearer {owner_a_tok}"},
    )
    assert added.status_code == 201

    members = client.get(
        f"/api/v1/organizations/{org_id}/members",
        headers={"Authorization": f"Bearer {owner_a_tok}"},
    ).json()
    orig_membership = next(m for m in members if m["email"] == "orig-owner@example.com")

    demoted = client.patch(
        f"/api/v1/organizations/{org_id}/members/{orig_membership['membership_id']}",
        json={"role_code": "admin"},
        headers={"Authorization": f"Bearer {owner_a_tok}"},
    )
    assert demoted.status_code == 200
    assert demoted.json()["role_code"] == "admin"

    with next(db_session_manager.get_session()) as session:
        db_org = session.get(OrganizationModel, org_id)
        assert db_org is not None
        assert db_org.owner_user_id == owner_b_id


def test_audit_immutability_sanitization_and_rbac_denial_logging(
    client: TestClient, db_session_manager
) -> None:
    _, owner_tok, _ = _register_and_bearer_login(client, "aud-owner@example.com")
    _, emp_tok, _ = _register_and_bearer_login(client, "aud-emp@example.com")

    org_id = client.post(
        "/api/v1/organizations",
        json={"name": "Audit Org", "industry_key": "general"},
        headers={"Authorization": f"Bearer {owner_tok}"},
    ).json()["id"]
    client.post(
        f"/api/v1/organizations/{org_id}/members",
        json={"email": "aud-emp@example.com", "role_code": "employee"},
        headers={"Authorization": f"Bearer {owner_tok}"},
    )

    # Employee denied member listing -> RBAC denial audit event must be persisted.
    denied = client.get(
        f"/api/v1/organizations/{org_id}/members",
        headers={"Authorization": f"Bearer {emp_tok}"},
    )
    assert denied.status_code == 403

    with next(db_session_manager.get_session()) as session:
        rbac_event = session.scalar(
            select(AuditEventModel).where(AuditEventModel.event_type == "rbac.permission.denied")
        )
        assert rbac_event is not None
        assert rbac_event.outcome == "denied"
        assert rbac_event.organization_id == org_id

        # Metadata redaction check
        repo = SqlAlchemyAuditRepository(session)
        created = repo.record(
            event_type="security.redaction_test",
            outcome="success",
            correlation_id="corr-redaction",
            metadata={"password": "leak", "token": "secret-tok", "safe": "ok"},
        )
        session.commit()
        assert created.metadata_json["password"] == "[REDACTED]"
        assert created.metadata_json["token"] == "[REDACTED]"
        assert created.metadata_json["safe"] == "ok"

        # ORM-level append-only immutability check
        created.outcome = "tampered"
        with pytest.raises(PermissionError):
            session.commit()
        session.rollback()

        session.delete(created)
        with pytest.raises(PermissionError):
            session.commit()
        session.rollback()


def test_refresh_rotation_race_condition_revokes_family(
    client: TestClient, db_session_manager, test_settings: Settings
) -> None:
    _, _, raw_refresh = _register_and_bearer_login(client, "race@example.com")
    token_service = JwtAccessTokenService(
        secret_key=test_settings.JWT_SECRET_KEY,
        algorithm=test_settings.JWT_ALGORITHM,
        issuer=test_settings.JWT_ISSUER,
        audience=test_settings.JWT_AUDIENCE,
    )

    with next(db_session_manager.get_session()) as s1:
        svc1 = AuthService(s1, token_service=token_service)
        res1 = svc1.refresh_session(raw_refresh_token=raw_refresh, correlation_id="r1")
        assert res1.refresh_token != raw_refresh

    # Simulate second concurrent caller attempting rotation with original token.
    with next(db_session_manager.get_session()) as s2:
        svc2 = AuthService(s2, token_service=token_service)
        with pytest.raises(Exception) as exc_info:
            svc2.refresh_session(raw_refresh_token=raw_refresh, correlation_id="r2")
        assert getattr(exc_info.value, "code", None) == "REFRESH_TOKEN_REUSED"

    # Family is now revoked, so res1.refresh_token must also fail.
    with next(db_session_manager.get_session()) as s3:
        svc3 = AuthService(s3, token_service=token_service)
        with pytest.raises(Exception):
            svc3.refresh_session(raw_refresh_token=res1.refresh_token, correlation_id="r3")
