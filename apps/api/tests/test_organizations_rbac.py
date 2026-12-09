"""P1 organization, membership, RBAC, and Platform Super Admin boundary tests."""

from fastapi.testclient import TestClient

from backend.modules.identity_access.cli.provision_super_admin import (
    provision_super_admin,
)


def _auth_headers(client: TestClient, email: str, password: str = "StrongPass123!") -> dict[str, str]:
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": email.split("@")[0], "password": password},
    )
    assert reg.status_code in (201, 409)
    login = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
        headers={"X-Auth-Transport": "bearer"},
    )
    assert login.status_code == 200
    token = login.json()["access_token"]
    client.cookies.clear()
    return {"Authorization": f"Bearer {token}"}


def test_organization_creation_atomicity_and_multi_org_switching(
    client: TestClient,
) -> None:
    headers = _auth_headers(client, "owner@example.com")

    org1 = client.post(
        "/api/v1/organizations",
        json={"name": "Alpha Realty", "industry_key": "real_estate"},
        headers=headers,
    )
    assert org1.status_code == 201
    org1_id = org1.json()["id"]

    org2 = client.post(
        "/api/v1/organizations",
        json={"name": "Beta Clinics", "industry_key": "healthcare"},
        headers=headers,
    )
    assert org2.status_code == 201
    org2_id = org2.json()["id"]

    orgs = client.get("/api/v1/organizations", headers=headers)
    assert orgs.status_code == 200
    assert len(orgs.json()) == 2
    assert all(item["role_code"] == "owner" for item in orgs.json())

    switched = client.post(
        "/api/v1/organizations/switch",
        json={"organization_id": org2_id},
        headers=headers,
    )
    assert switched.status_code == 200
    assert switched.json()["organization"]["id"] == org2_id
    new_token = switched.json()["access_token"]

    me = client.get(
        "/api/v1/users/me", headers={"Authorization": f"Bearer {new_token}"}
    )
    assert me.status_code == 200
    assert me.json()["active_organization_id"] == org2_id
    assert me.json()["active_role_code"] == "owner"
    assert org1_id != org2_id


def test_rbac_matrix_escalation_prevention_and_last_owner_protection(
    client: TestClient,
) -> None:
    owner_h = _auth_headers(client, "rbac-owner@example.com")
    admin_h = _auth_headers(client, "rbac-admin@example.com")
    manager_h = _auth_headers(client, "rbac-manager@example.com")
    employee_h = _auth_headers(client, "rbac-employee@example.com")

    org_res = client.post(
        "/api/v1/organizations",
        json={"name": "Universal Corp", "industry_key": "financial_services"},
        headers=owner_h,
    )
    org_id = org_res.json()["id"]

    # Owner adds Admin, Manager, and Employee.
    add_admin = client.post(
        f"/api/v1/organizations/{org_id}/members",
        json={"email": "rbac-admin@example.com", "role_code": "admin"},
        headers=owner_h,
    )
    assert add_admin.status_code == 201
    admin_member_id = add_admin.json()["membership_id"]

    add_mgr = client.post(
        f"/api/v1/organizations/{org_id}/members",
        json={"email": "rbac-manager@example.com", "role_code": "manager"},
        headers=owner_h,
    )
    assert add_mgr.status_code == 201
    mgr_member_id = add_mgr.json()["membership_id"]

    add_emp = client.post(
        f"/api/v1/organizations/{org_id}/members",
        json={"email": "rbac-employee@example.com", "role_code": "employee"},
        headers=owner_h,
    )
    assert add_emp.status_code == 201

    # Duplicate membership rejected.
    dup_emp = client.post(
        f"/api/v1/organizations/{org_id}/members",
        json={"email": "rbac-employee@example.com", "role_code": "employee"},
        headers=owner_h,
    )
    assert dup_emp.status_code == 409

    # Employee can read org profile, cannot read members or update org.
    assert client.get(f"/api/v1/organizations/{org_id}", headers=employee_h).status_code == 200
    assert client.get(f"/api/v1/organizations/{org_id}/members", headers=employee_h).status_code == 403
    assert (
        client.patch(
            f"/api/v1/organizations/{org_id}",
            json={"name": "Hacked"},
            headers=employee_h,
        ).status_code
        == 403
    )

    # Manager can read members, cannot add/update members or update org.
    assert client.get(f"/api/v1/organizations/{org_id}/members", headers=manager_h).status_code == 200
    assert (
        client.post(
            f"/api/v1/organizations/{org_id}/members",
            json={"email": "other@example.com", "role_code": "employee"},
            headers=manager_h,
        ).status_code
        == 403
    )
    assert (
        client.patch(
            f"/api/v1/organizations/{org_id}",
            json={"name": "Mgr Edit"},
            headers=manager_h,
        ).status_code
        == 403
    )

    # Admin can update org and modify manager, but CANNOT escalate anyone to owner or modify owner!
    assert (
        client.patch(
            f"/api/v1/organizations/{org_id}",
            json={"name": "Universal Corp Updated"},
            headers=admin_h,
        ).status_code
        == 200
    )
    escalate = client.patch(
        f"/api/v1/organizations/{org_id}/members/{mgr_member_id}",
        json={"role_code": "owner"},
        headers=admin_h,
    )
    assert escalate.status_code == 403

    members = client.get(f"/api/v1/organizations/{org_id}/members", headers=owner_h).json()
    owner_member = next(m for m in members if m["role_code"] == "owner")

    admin_edits_owner = client.patch(
        f"/api/v1/organizations/{org_id}/members/{owner_member['membership_id']}",
        json={"status": "suspended"},
        headers=admin_h,
    )
    assert admin_edits_owner.status_code == 403

    # Last active owner cannot demote or deactivate themselves.
    demote_last = client.patch(
        f"/api/v1/organizations/{org_id}/members/{owner_member['membership_id']}",
        json={"role_code": "admin"},
        headers=owner_h,
    )
    assert demote_last.status_code == 409

    deactivate_last = client.patch(
        f"/api/v1/organizations/{org_id}/members/{owner_member['membership_id']}",
        json={"status": "deactivated"},
        headers=owner_h,
    )
    assert deactivate_last.status_code == 409

    # Owner CAN demote admin -> manager.
    demote_admin = client.patch(
        f"/api/v1/organizations/{org_id}/members/{admin_member_id}",
        json={"role_code": "manager"},
        headers=owner_h,
    )
    assert demote_admin.status_code == 200
    assert demote_admin.json()["role_code"] == "manager"


def test_platform_super_admin_separation_and_cli_provisioning(
    client: TestClient, db_session_manager
) -> None:
    owner_h = _auth_headers(client, "tenant-owner@example.com")
    client.post(
        "/api/v1/organizations",
        json={"name": "Tenant Org", "industry_key": "education"},
        headers=owner_h,
    )

    # Tenant owner NEVER gets Platform Super Admin access.
    denied = client.get("/api/v1/platform/overview", headers=owner_h)
    assert denied.status_code == 403
    assert denied.json()["error"]["code"] == "PLATFORM_ADMIN_REQUIRED"

    # Provision Platform Super Admin using the secure CLI function against the test DB manager.
    class _DirectManagerWrapper:
        def __init__(self, _cfg) -> None:
            self._inner = db_session_manager

        def get_session(self):
            return self._inner.get_session()

        def dispose(self) -> None:
            return None

    super_id = provision_super_admin(
        session_manager_factory=_DirectManagerWrapper,
        database_url="postgresql+psycopg://unused:unused@127.0.0.1:5432/unused",
        email="superadmin@matrix.internal",
        full_name="Platform Operator",
        password="SuperAdminPassword123!",
    )
    assert super_id

    sa_login = client.post(
        "/api/v1/auth/login",
        json={"email": "superadmin@matrix.internal", "password": "SuperAdminPassword123!"},
        headers={"X-Auth-Transport": "bearer"},
    )
    assert sa_login.status_code == 200
    sa_headers = {"Authorization": f"Bearer {sa_login.json()['access_token']}"}
    client.cookies.clear()

    overview = client.get("/api/v1/platform/overview", headers=sa_headers)
    assert overview.status_code == 200
    assert overview.json()["total_organizations"] == 1
    assert overview.json()["total_users"] == 2

    # Platform Super Admin does NOT automatically gain membership in Tenant Org!
    orgs = client.get("/api/v1/organizations", headers=sa_headers)
    assert orgs.status_code == 200
    assert orgs.json() == []
