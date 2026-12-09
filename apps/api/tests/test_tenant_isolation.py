"""Release-blocking P1 tenant isolation negative tests."""

from fastapi.testclient import TestClient
import pytest

from backend.modules.organization.adapters.repositories import (
    SqlAlchemyOrganizationRepository,
)
from backend.platform.errors.exceptions import OrganizationContextRequiredError


def _setup_tenant_owner(client: TestClient, email: str, org_name: str) -> tuple[dict[str, str], str]:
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
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    client.cookies.clear()

    org = client.post(
        "/api/v1/organizations",
        json={"name": org_name, "industry_key": "services"},
        headers=headers,
    )
    assert org.status_code == 201
    return headers, org.json()["id"]


def test_cross_tenant_read_write_and_member_access_denied(client: TestClient) -> None:
    tenant_a_h, org_a_id = _setup_tenant_owner(client, "a-owner@example.com", "Tenant A")
    tenant_b_h, org_b_id = _setup_tenant_owner(client, "b-owner@example.com", "Tenant B")

    # Get a membership ID inside Tenant B.
    b_members = client.get(f"/api/v1/organizations/{org_b_id}/members", headers=tenant_b_h)
    assert b_members.status_code == 200
    b_member_id = b_members.json()[0]["membership_id"]

    # Tenant A cannot read Tenant B profile.
    assert client.get(f"/api/v1/organizations/{org_b_id}", headers=tenant_a_h).status_code == 403

    # Tenant A cannot update Tenant B profile.
    assert (
        client.patch(
            f"/api/v1/organizations/{org_b_id}",
            json={"name": "Hijacked B"},
            headers=tenant_a_h,
        ).status_code
        == 403
    )

    # Tenant A cannot list, add, or modify Tenant B members.
    assert client.get(f"/api/v1/organizations/{org_b_id}/members", headers=tenant_a_h).status_code == 403
    assert (
        client.post(
            f"/api/v1/organizations/{org_b_id}/members",
            json={"email": "a-owner@example.com", "role_code": "owner"},
            headers=tenant_a_h,
        ).status_code
        == 403
    )
    assert (
        client.patch(
            f"/api/v1/organizations/{org_b_id}/members/{b_member_id}",
            json={"role_code": "employee"},
            headers=tenant_a_h,
        ).status_code
        == 403
    )

    # Tenant A cannot switch active context to Tenant B.
    switch_res = client.post(
        "/api/v1/organizations/switch",
        json={"organization_id": org_b_id},
        headers=tenant_a_h,
    )
    assert switch_res.status_code == 403
    assert switch_res.json()["error"]["code"] == "ORGANIZATION_ACCESS_DENIED"

    # Forged X-Organization-ID header mismatched with path or pointing to Tenant B is rejected.
    forged_header = client.get(
        f"/api/v1/organizations/{org_a_id}",
        headers={**tenant_a_h, "X-Organization-ID": org_b_id},
    )
    assert forged_header.status_code == 403
    assert forged_header.json()["error"]["code"] == "TENANT_CONTEXT_MISMATCH"

    forged_b = client.get(
        f"/api/v1/organizations/{org_b_id}",
        headers={**tenant_a_h, "X-Organization-ID": org_b_id},
    )
    assert forged_b.status_code == 403


def test_suspended_membership_loses_tenant_access(client: TestClient) -> None:
    owner_h, org_id = _setup_tenant_owner(client, "susp-owner@example.com", "Suspend Org")
    reg_emp = client.post(
        "/api/v1/auth/register",
        json={"email": "susp-emp@example.com", "full_name": "Emp", "password": "StrongPass123!"},
    )
    assert reg_emp.status_code == 201

    added = client.post(
        f"/api/v1/organizations/{org_id}/members",
        json={"email": "susp-emp@example.com", "role_code": "employee"},
        headers=owner_h,
    )
    assert added.status_code == 201
    emp_member_id = added.json()["membership_id"]

    emp_login = client.post(
        "/api/v1/auth/login",
        json={"email": "susp-emp@example.com", "password": "StrongPass123!"},
        headers={"X-Auth-Transport": "bearer"},
    )
    emp_h = {"Authorization": f"Bearer {emp_login.json()['access_token']}"}
    client.cookies.clear()
    assert client.get(f"/api/v1/organizations/{org_id}", headers=emp_h).status_code == 200

    # Owner suspends employee; employee's existing token must immediately lose org access.
    suspend_res = client.patch(
        f"/api/v1/organizations/{org_id}/members/{emp_member_id}",
        json={"status": "suspended"},
        headers=owner_h,
    )
    assert suspend_res.status_code == 200
    assert client.get(f"/api/v1/organizations/{org_id}", headers=emp_h).status_code == 403


def test_repository_guard_fails_closed_without_tenant_context(
    db_session_manager,
) -> None:
    with next(db_session_manager.get_session()) as session:
        repo = SqlAlchemyOrganizationRepository(session)
        with pytest.raises(OrganizationContextRequiredError):
            repo.get_scoped_organization(None)  # type: ignore[arg-type]
        with pytest.raises(OrganizationContextRequiredError):
            repo.list_scoped_members(None)  # type: ignore[arg-type]
