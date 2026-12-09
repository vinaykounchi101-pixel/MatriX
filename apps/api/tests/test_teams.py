"""Automated tests for tenant-scoped teams and team memberships (Slice 1)."""

from fastapi.testclient import TestClient
import pytest
from sqlalchemy.exc import IntegrityError

from backend.modules.audit.adapters.models import AuditEventModel
from backend.modules.organization.adapters.models import TeamMembershipModel, TeamModel
from backend.platform.persistence.database import utc_now


def _register_and_login(client: TestClient, email: str, full_name: str) -> dict[str, str]:
    reg = client.post(
        "/api/v1/auth/register",
        json={"email": email, "full_name": full_name, "password": "StrongPass123!"},
    )
    assert reg.status_code == 201
    login = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "StrongPass123!"},
        headers={"X-Auth-Transport": "bearer"},
    )
    assert login.status_code == 200
    client.cookies.clear()
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


def _create_org(client: TestClient, auth_headers: dict[str, str], name: str) -> str:
    res = client.post(
        "/api/v1/organizations",
        json={"name": name, "industry_key": "technology"},
        headers=auth_headers,
    )
    assert res.status_code == 201
    return res.json()["id"]


def test_team_crud_multi_team_history_and_validations(
    client: TestClient, db_session_manager
) -> None:
    owner_h = _register_and_login(client, "team-owner@example.com", "Team Owner")
    emp_h = _register_and_login(client, "team-emp@example.com", "Team Employee")
    mgr_h = _register_and_login(client, "team-mgr@example.com", "Team Manager")

    org_id = _create_org(client, owner_h, "Alpha Org")
    owner_ctx = {**owner_h, "X-Organization-ID": org_id}
    emp_ctx = {**emp_h, "X-Organization-ID": org_id}
    mgr_ctx = {**mgr_h, "X-Organization-ID": org_id}

    # Add employee and manager memberships to org.
    emp_member = client.post(
        f"/api/v1/organizations/{org_id}/members",
        json={"email": "team-emp@example.com", "role_code": "employee"},
        headers=owner_ctx,
    )
    assert emp_member.status_code == 201
    emp_membership_id = emp_member.json()["membership_id"]

    mgr_member = client.post(
        f"/api/v1/organizations/{org_id}/members",
        json={"email": "team-mgr@example.com", "role_code": "manager"},
        headers=owner_ctx,
    )
    assert mgr_member.status_code == 201
    mgr_membership_id = mgr_member.json()["membership_id"]

    # RBAC: employee and manager cannot create teams; owner can.
    assert (
        client.post(
            "/api/v1/teams",
            json={"name": "Inbound"},
            headers=emp_ctx,
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/api/v1/teams",
            json={"name": "Inbound"},
            headers=mgr_ctx,
        ).status_code
        == 403
    )

    t1 = client.post(
        "/api/v1/teams",
        json={"name": "Onboarding", "description": "Customer onboarding team"},
        headers=owner_ctx,
    )
    assert t1.status_code == 201
    t1_id = t1.json()["id"]

    t2 = client.post(
        "/api/v1/teams",
        json={"name": "Enterprise Success"},
        headers=owner_ctx,
    )
    assert t2.status_code == 201
    t2_id = t2.json()["id"]

    # Employee can list & read teams.
    listed = client.get("/api/v1/teams", headers=emp_ctx)
    assert listed.status_code == 200
    assert {t["name"] for t in listed.json()} == {"Enterprise Success", "Onboarding"}
    assert client.get(f"/api/v1/teams/{t1_id}", headers=emp_ctx).status_code == 200

    # Assign the same user to multiple teams.
    add1 = client.post(
        f"/api/v1/teams/{t1_id}/members",
        json={"membership_id": emp_membership_id},
        headers=owner_ctx,
    )
    assert add1.status_code == 201
    add2 = client.post(
        f"/api/v1/teams/{t2_id}/members",
        json={"membership_id": emp_membership_id},
        headers=owner_ctx,
    )
    assert add2.status_code == 201

    # Duplicate active assignment to same team rejected.
    dup = client.post(
        f"/api/v1/teams/{t1_id}/members",
        json={"membership_id": emp_membership_id},
        headers=owner_ctx,
    )
    assert dup.status_code == 409

    # Employee cannot assign or remove team members.
    assert (
        client.post(
            f"/api/v1/teams/{t1_id}/members",
            json={"membership_id": mgr_membership_id},
            headers=emp_ctx,
        ).status_code
        == 403
    )

    # Remove member retains history and allows re-adding later.
    rem = client.delete(
        f"/api/v1/teams/{t1_id}/members/{emp_membership_id}",
        headers=owner_ctx,
    )
    assert rem.status_code == 204

    active_members = client.get(f"/api/v1/teams/{t1_id}/members", headers=owner_ctx)
    assert active_members.status_code == 200
    assert active_members.json() == []

    history_members = client.get(
        f"/api/v1/teams/{t1_id}/members?include_removed=true",
        headers=owner_ctx,
    )
    assert history_members.status_code == 200
    assert len(history_members.json()) == 1
    assert history_members.json()[0]["status"] == "removed"
    assert history_members.json()[0]["removed_at"] is not None

    readd = client.post(
        f"/api/v1/teams/{t1_id}/members",
        json={"membership_id": emp_membership_id},
        headers=owner_ctx,
    )
    assert readd.status_code == 201
    full_history = client.get(
        f"/api/v1/teams/{t1_id}/members?include_removed=true",
        headers=owner_ctx,
    )
    assert len(full_history.json()) == 2
    assert {m["status"] for m in full_history.json()} == {"removed", "active"}

    # Deactivate team and reject assigning members to inactive team.
    deact = client.patch(
        f"/api/v1/teams/{t2_id}",
        json={"name": "Enterprise Legacy", "status": "inactive"},
        headers=owner_ctx,
    )
    assert deact.status_code == 200
    assert deact.json()["status"] == "inactive"

    inactive_assign = client.post(
        f"/api/v1/teams/{t2_id}/members",
        json={"membership_id": mgr_membership_id},
        headers=owner_ctx,
    )
    assert inactive_assign.status_code == 409

    # Reject assigning a suspended org member to a team.
    susp = client.patch(
        f"/api/v1/organizations/{org_id}/members/{mgr_membership_id}",
        json={"status": "suspended"},
        headers=owner_ctx,
    )
    assert susp.status_code == 200
    invalid_assign = client.post(
        f"/api/v1/teams/{t1_id}/members",
        json={"membership_id": mgr_membership_id},
        headers=owner_ctx,
    )
    assert invalid_assign.status_code == 422

    # Audit events recorded for team lifecycle & memberships.
    session_gen = db_session_manager.get_session()
    session = next(session_gen)
    try:
        events = (
            session.query(AuditEventModel)
            .filter(AuditEventModel.organization_id == org_id)
            .all()
        )
        event_types = {e.event_type for e in events}
        assert {
            "team.created",
            "team.updated",
            "team.member.added",
            "team.member.removed",
        }.issubset(event_types)
    finally:
        session_gen.close()


def test_team_cross_tenant_denial_and_db_fk_integrity(
    client: TestClient, db_session_manager
) -> None:
    a_h = _register_and_login(client, "ta@example.com", "Tenant A")
    b_h = _register_and_login(client, "tb@example.com", "Tenant B")
    org_a = _create_org(client, a_h, "Org A")
    org_b = _create_org(client, b_h, "Org B")

    a_ctx = {**a_h, "X-Organization-ID": org_a}
    b_ctx = {**b_h, "X-Organization-ID": org_b}

    team_b = client.post(
        "/api/v1/teams",
        json={"name": "Beta Ops"},
        headers=b_ctx,
    )
    assert team_b.status_code == 201
    team_b_id = team_b.json()["id"]

    # Obtain Tenant A's membership ID and Tenant B's membership ID.
    a_member_id = client.get(
        f"/api/v1/organizations/{org_a}/members", headers=a_ctx
    ).json()[0]["membership_id"]
    b_member_id = client.get(
        f"/api/v1/organizations/{org_b}/members", headers=b_ctx
    ).json()[0]["membership_id"]

    # Tenant A cannot access Tenant B's team using Tenant A context or forged X-Organization-ID.
    assert client.get(f"/api/v1/teams/{team_b_id}", headers=a_ctx).status_code == 404
    assert (
        client.patch(
            f"/api/v1/teams/{team_b_id}",
            json={"name": "Hijacked"},
            headers=a_ctx,
        ).status_code
        == 404
    )
    assert (
        client.get(
            f"/api/v1/teams/{team_b_id}",
            headers={**a_h, "X-Organization-ID": org_b},
        ).status_code
        == 403
    )

    # Tenant B cannot assign Tenant A's membership ID into Tenant B's team.
    cross_assign = client.post(
        f"/api/v1/teams/{team_b_id}/members",
        json={"membership_id": a_member_id},
        headers=b_ctx,
    )
    assert cross_assign.status_code == 422

    # Direct DB composite foreign key enforces same-tenant team_id and membership_id.
    session_gen = db_session_manager.get_session()
    session = next(session_gen)
    try:
        bad_tm = TeamMembershipModel(
            organization_id=org_a,
            team_id=team_b_id,
            membership_id=b_member_id,
            status="active",
            joined_at=utc_now(),
        )
        session.add(bad_tm)
        with pytest.raises(IntegrityError):
            session.flush()
        session.rollback()

        # Case-insensitive team name uniqueness enforced at DB level per organization.
        t_dup_case = TeamModel(
            organization_id=org_b,
            name="beta ops",
            status="active",
        )
        session.add(t_dup_case)
        with pytest.raises(IntegrityError):
            session.flush()
        session.rollback()

        # Same team name (any case) IS permitted inside a different organization.
        t_other_org = TeamModel(
            organization_id=org_a,
            name="beta ops",
            status="active",
        )
        session.add(t_other_org)
        session.flush()
        session.rollback()
    finally:
        session_gen.close()
