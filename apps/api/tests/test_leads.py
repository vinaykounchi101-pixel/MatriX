"""Automated tests for Slice 2 Lead Management, scope visibility, and Lead custom fields."""

from fastapi.testclient import TestClient
import pytest
from sqlalchemy.exc import IntegrityError

from backend.modules.audit.adapters.models import AuditEventModel
from backend.modules.crm.adapters.models import (
    AccountModel,
    ContactModel,
    CustomFieldValueModel,
    LeadModel,
)
from backend.modules.crm.application.lead_service import LeadService
from backend.modules.organization.adapters.models import (
    OrganizationMembershipModel,
    OrganizationModel,
    TeamModel,
)
from backend.platform.authorization import Permission, permissions_for_role
from backend.platform.context import TenantContext
from backend.platform.errors import ConflictError, PermissionDeniedError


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
        json={"name": name, "industry_key": "real_estate"},
        headers=auth_headers,
    )
    assert res.status_code == 201
    return res.json()["id"]


def test_lead_crud_lifecycle_assignments_and_all_12_custom_fields(
    client: TestClient, db_session_manager
) -> None:
    owner_h = _register_and_login(client, "lead-owner@example.com", "Lead Owner")
    emp_h = _register_and_login(client, "lead-emp@example.com", "Lead Rep")
    org_id = _create_org(client, owner_h, "Horizon Properties")

    owner_ctx = {**owner_h, "X-Organization-ID": org_id}
    emp_ctx = {**emp_h, "X-Organization-ID": org_id}

    emp_membership_id = client.post(
        f"/api/v1/organizations/{org_id}/members",
        json={"email": "lead-emp@example.com", "role_code": "employee"},
        headers=owner_ctx,
    ).json()["membership_id"]

    # Create active and inactive teams for assignment validation.
    active_team = client.post(
        "/api/v1/teams", json={"name": "Residential"}, headers=owner_ctx
    ).json()
    other_team = client.post(
        "/api/v1/teams", json={"name": "Commercial"}, headers=owner_ctx
    ).json()
    inactive_team = client.post(
        "/api/v1/teams", json={"name": "Legacy Team"}, headers=owner_ctx
    ).json()
    client.patch(
        f"/api/v1/teams/{inactive_team['id']}",
        json={"status": "inactive"},
        headers=owner_ctx,
    )

    # Assign employee to Residential only; owner & assigned_team remain independent.
    assert (
        client.post(
            f"/api/v1/teams/{active_team['id']}/members",
            json={"membership_id": emp_membership_id},
            headers=owner_ctx,
        ).status_code
        == 201
    )

    # Create all 12 custom-field types for Lead (including 1 required field & 1 select to archive later).
    lead_defs = [
        {"entity_type": "lead", "field_key": "campaign_code", "label": "Campaign Code", "field_type": "text", "is_required": True},
        {"entity_type": "lead", "field_key": "call_summary_note", "label": "Summary", "field_type": "long_text"},
        {"entity_type": "lead", "field_key": "units_requested", "label": "Units", "field_type": "integer"},
        {"entity_type": "lead", "field_key": "score_weight", "label": "Weight", "field_type": "decimal"},
        {"entity_type": "lead", "field_key": "consent_granted", "label": "Consent", "field_type": "boolean"},
        {"entity_type": "lead", "field_key": "target_move_date", "label": "Move Date", "field_type": "date"},
        {
            "entity_type": "lead",
            "field_key": "priority_band",
            "label": "Priority",
            "field_type": "single_select",
            "options": ["low", "medium", "high"],
        },
        {
            "entity_type": "lead",
            "field_key": "regions",
            "label": "Regions",
            "field_type": "multi_select",
            "options": ["north", "south", "west"],
        },
        {"entity_type": "lead", "field_key": "listing_url", "label": "Listing URL", "field_type": "url"},
        {"entity_type": "lead", "field_key": "secondary_email", "label": "Secondary Email", "field_type": "email"},
        {"entity_type": "lead", "field_key": "whatsapp_phone", "label": "WhatsApp", "field_type": "phone"},
        {"entity_type": "lead", "field_key": "estimated_budget", "label": "Estimated Budget", "field_type": "currency"},
    ]
    def_ids: dict[str, str] = {}
    for payload in lead_defs:
        res = client.post("/api/v1/custom-fields", json=payload, headers=owner_ctx)
        assert res.status_code == 201, res.text
        def_ids[payload["field_key"]] = res.json()["id"]

    # Missing required custom field or invalid select option rejected (422).
    assert (
        client.post(
            "/api/v1/leads",
            json={"first_name": "Missing", "custom_fields": {"units_requested": 2}},
            headers=owner_ctx,
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/api/v1/leads",
            json={
                "first_name": "BadSelect",
                "custom_fields": {"campaign_code": "C-1", "priority_band": "urgent"},
            },
            headers=owner_ctx,
        ).status_code
        == 422
    )

    # Unsupported lifecycle status including 'converted' rejected cleanly (no conversion in Slice 2).
    for invalid_status in ("converted", "won", "closed"):
        assert (
            client.post(
                "/api/v1/leads",
                json={
                    "first_name": "InvalidLifecycle",
                    "lead_status": invalid_status,
                    "custom_fields": {"campaign_code": "C-1"},
                },
                headers=owner_ctx,
            ).status_code
            == 422
        )

    # Reject assignment to inactive team (409).
    assert (
        client.post(
            "/api/v1/leads",
            json={
                "first_name": "InactiveTeam",
                "assigned_team_id": inactive_team["id"],
                "custom_fields": {"campaign_code": "C-1"},
            },
            headers=owner_ctx,
        ).status_code
        == 409
    )

    # Create Lead with independent owner=emp_membership_id, assigned_team=other_team (Owner/Admin can assign independently),
    # and all 12 typed custom fields.
    created = client.post(
        "/api/v1/leads",
        json={
            "first_name": "Rohan",
            "last_name": "Mehta",
            "company_name": "Mehta Builders",
            "email": "Rohan.Mehta@Builders.Example",
            "phone": "+91-98100-12345",
            "alternate_phone": "+91-98100-54321",
            "website": "https://mehtabuilders.example",
            "industry": "Real Estate",
            "source": "Inbound_Call",
            "lead_status": "new",
            "description": "Interested in 3 commercial units.",
            "owner_membership_id": emp_membership_id,
            "assigned_team_id": other_team["id"],
            "custom_fields": {
                "campaign_code": "CAMP-Q4",
                "call_summary_note": "Requested brochure and pricing.",
                "units_requested": 3,
                "score_weight": "0.875",
                "consent_granted": True,
                "target_move_date": "2027-03-15",
                "priority_band": "high",
                "regions": ["north", "west"],
                "listing_url": "https://horizon.example/listings/301",
                "secondary_email": "Office@Builders.Example",
                "whatsapp_phone": "+91-98100-99999",
                "estimated_budget": {"amount": "450000.25", "currency": "inr"},
            },
        },
        headers=owner_ctx,
    )
    assert created.status_code == 201, created.text
    lead = created.json()
    lead_id = lead["id"]
    assert lead["display_name"] == "Rohan Mehta"
    assert lead["source"] == "inbound_call"
    assert lead["lead_status"] == "new"
    assert lead["owner_membership_id"] == emp_membership_id
    assert lead["assigned_team_id"] == other_team["id"]
    assert lead["custom_fields"]["estimated_budget"] == {
        "amount": "450000.2500",
        "currency": "INR",
    }
    assert lead["custom_fields"]["score_weight"] == "0.8750"
    assert lead["custom_fields"]["regions"] == ["north", "west"]

    # Update lifecycle status + reassign team & custom fields; verify audit history.
    updated = client.patch(
        f"/api/v1/leads/{lead_id}",
        json={
            "lead_status": "qualified",
            "assigned_team_id": active_team["id"],
            "custom_fields": {"units_requested": 5},
        },
        headers=owner_ctx,
    )
    assert updated.status_code == 200
    assert updated.json()["lead_status"] == "qualified"
    assert updated.json()["assigned_team_id"] == active_team["id"]
    assert updated.json()["custom_fields"]["units_requested"] == 5

    # Archive priority_band custom-field definition: historical value persists on reads, new writes fail.
    assert (
        client.post(
            f"/api/v1/custom-fields/{def_ids['priority_band']}/archive",
            headers=owner_ctx,
        ).status_code
        == 200
    )
    assert (
        client.patch(
            f"/api/v1/leads/{lead_id}",
            json={"custom_fields": {"priority_band": "low"}},
            headers=owner_ctx,
        ).status_code
        == 422
    )
    assert (
        client.get(f"/api/v1/leads/{lead_id}", headers=owner_ctx).json()["custom_fields"][
            "priority_band"
        ]
        == "high"
    )

    # Employee cannot archive Lead (403); Owner can archive (200).
    assert (
        client.post(f"/api/v1/leads/{lead_id}/archive", headers=emp_ctx).status_code
        == 403
    )
    archived = client.post(f"/api/v1/leads/{lead_id}/archive", headers=owner_ctx)
    assert archived.status_code == 200
    assert archived.json()["status"] == "archived"
    assert archived.json()["archived_at"] is not None

    # Archived Lead rejects edits (409) while retaining custom-field history and audit logs.
    assert (
        client.patch(
            f"/api/v1/leads/{lead_id}",
            json={"lead_status": "contacted"},
            headers=owner_ctx,
        ).status_code
        == 409
    )

    history = client.get(f"/api/v1/leads/{lead_id}/history", headers=owner_ctx)
    assert history.status_code == 200
    event_types = {ev["event_type"] for ev in history.json()}
    assert {"crm.lead.created", "crm.lead.updated", "crm.lead.archived"}.issubset(
        event_types
    )
    upd_event = [ev for ev in history.json() if ev["event_type"] == "crm.lead.updated"][0]
    assert upd_event["metadata"]["previous_assigned_team_id"] == other_team["id"]
    assert upd_event["metadata"]["new_assigned_team_id"] == active_team["id"]
    assert upd_event["metadata"]["previous_lead_status"] == "new"
    assert upd_event["metadata"]["new_lead_status"] == "qualified"


def test_lead_role_team_owner_visibility_and_assignment_boundaries(
    client: TestClient, db_session_manager
) -> None:
    owner_h = _register_and_login(client, "scope-owner@example.com", "Org Owner")
    mgr_h = _register_and_login(client, "scope-mgr@example.com", "Team A Manager")
    emp1_h = _register_and_login(client, "scope-emp1@example.com", "Team A Rep 1")
    emp2_h = _register_and_login(client, "scope-emp2@example.com", "Team A Rep 2")
    emp3_h = _register_and_login(client, "scope-emp3@example.com", "Team B Rep")

    org_id = _create_org(client, owner_h, "Scoped Org")
    owner_ctx = {**owner_h, "X-Organization-ID": org_id}
    mgr_ctx = {**mgr_h, "X-Organization-ID": org_id}
    emp1_ctx = {**emp1_h, "X-Organization-ID": org_id}
    emp2_ctx = {**emp2_h, "X-Organization-ID": org_id}

    mgr_mid = client.post(
        f"/api/v1/organizations/{org_id}/members",
        json={"email": "scope-mgr@example.com", "role_code": "manager"},
        headers=owner_ctx,
    ).json()["membership_id"]
    emp1_mid = client.post(
        f"/api/v1/organizations/{org_id}/members",
        json={"email": "scope-emp1@example.com", "role_code": "employee"},
        headers=owner_ctx,
    ).json()["membership_id"]
    emp2_mid = client.post(
        f"/api/v1/organizations/{org_id}/members",
        json={"email": "scope-emp2@example.com", "role_code": "employee"},
        headers=owner_ctx,
    ).json()["membership_id"]
    emp3_mid = client.post(
        f"/api/v1/organizations/{org_id}/members",
        json={"email": "scope-emp3@example.com", "role_code": "employee"},
        headers=owner_ctx,
    ).json()["membership_id"]

    team_a = client.post("/api/v1/teams", json={"name": "Team A"}, headers=owner_ctx).json()
    team_b = client.post("/api/v1/teams", json={"name": "Team B"}, headers=owner_ctx).json()

    # Team A = {mgr, emp1, emp2}; Team B = {emp3}.
    for mid in (mgr_mid, emp1_mid, emp2_mid):
        assert (
            client.post(
                f"/api/v1/teams/{team_a['id']}/members",
                json={"membership_id": mid},
                headers=owner_ctx,
            ).status_code
            == 201
        )
    assert (
        client.post(
            f"/api/v1/teams/{team_b['id']}/members",
            json={"membership_id": emp3_mid},
            headers=owner_ctx,
        ).status_code
        == 201
    )

    # Create leads across scopes:
    l_emp1 = client.post(
        "/api/v1/leads",
        json={
            "first_name": "OwnedByEmp1",
            "owner_membership_id": emp1_mid,
            "assigned_team_id": team_a["id"],
        },
        headers=owner_ctx,
    ).json()["id"]
    l_emp2 = client.post(
        "/api/v1/leads",
        json={
            "first_name": "OwnedByEmp2",
            "owner_membership_id": emp2_mid,
            "assigned_team_id": team_a["id"],
        },
        headers=owner_ctx,
    ).json()["id"]
    l_queue_a = client.post(
        "/api/v1/leads",
        json={
            "first_name": "TeamAQueue",
            "owner_membership_id": None,
            "assigned_team_id": team_a["id"],
        },
        headers=owner_ctx,
    ).json()["id"]
    l_team_b = client.post(
        "/api/v1/leads",
        json={
            "first_name": "TeamBLead",
            "owner_membership_id": emp3_mid,
            "assigned_team_id": team_b["id"],
        },
        headers=owner_ctx,
    ).json()["id"]

    # Owner sees all 4 leads.
    assert {
        i["id"] for i in client.get("/api/v1/leads", headers=owner_ctx).json()["items"]
    } == {l_emp1, l_emp2, l_queue_a, l_team_b}

    # Manager of Team A sees Team A leads (emp1, emp2, queue_a) and CANNOT see/update/archive Team B's lead.
    assert {
        i["id"] for i in client.get("/api/v1/leads", headers=mgr_ctx).json()["items"]
    } == {l_emp1, l_emp2, l_queue_a}
    assert client.get(f"/api/v1/leads/{l_team_b}", headers=mgr_ctx).status_code == 403
    assert (
        client.patch(
            f"/api/v1/leads/{l_team_b}",
            json={"lead_status": "contacted"},
            headers=mgr_ctx,
        ).status_code
        == 403
    )
    assert (
        client.post(f"/api/v1/leads/{l_team_b}/archive", headers=mgr_ctx).status_code
        == 403
    )

    # Manager cannot reassign Lead outside their team scope (e.g. to Team B or emp3).
    assert (
        client.patch(
            f"/api/v1/leads/{l_emp1}",
            json={"owner_membership_id": emp3_mid},
            headers=mgr_ctx,
        ).status_code
        == 403
    )
    assert (
        client.patch(
            f"/api/v1/leads/{l_emp1}",
            json={"assigned_team_id": team_b["id"]},
            headers=mgr_ctx,
        ).status_code
        == 403
    )
    # Manager CAN reassign within Team A.
    reassign_ok = client.patch(
        f"/api/v1/leads/{l_emp1}",
        json={"owner_membership_id": emp2_mid},
        headers=mgr_ctx,
    )
    assert reassign_ok.status_code == 200
    assert reassign_ok.json()["owner_membership_id"] == emp2_mid

    # Restore owner to emp1 for Employee scope checks.
    client.patch(
        f"/api/v1/leads/{l_emp1}",
        json={"owner_membership_id": emp1_mid},
        headers=mgr_ctx,
    )

    # Employee 1 sees ONLY own Lead (l_emp1) + unassigned Team A queue (l_queue_a);
    # Employee 1 CANNOT see peer Employee 2's Lead or Team B's Lead.
    assert {
        i["id"] for i in client.get("/api/v1/leads", headers=emp1_ctx).json()["items"]
    } == {l_emp1, l_queue_a}
    assert client.get(f"/api/v1/leads/{l_emp2}", headers=emp1_ctx).status_code == 403
    assert client.get(f"/api/v1/leads/{l_team_b}", headers=emp1_ctx).status_code == 403

    # Employee 1 cannot reassign ownership to someone else or assign Lead to Team B.
    assert (
        client.patch(
            f"/api/v1/leads/{l_emp1}",
            json={"owner_membership_id": emp2_mid},
            headers=emp1_ctx,
        ).status_code
        == 403
    )
    assert (
        client.patch(
            f"/api/v1/leads/{l_emp1}",
            json={"assigned_team_id": team_b["id"]},
            headers=emp1_ctx,
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/api/v1/leads",
            json={"first_name": "BlockedAssign", "owner_membership_id": emp2_mid},
            headers=emp1_ctx,
        ).status_code
        == 403
    )

    # Removing Manager from Team A immediately revokes Team A visibility!
    assert (
        client.delete(
            f"/api/v1/teams/{team_a['id']}/members/{mgr_mid}",
            headers=owner_ctx,
        ).status_code
        == 204
    )
    assert client.get("/api/v1/leads", headers=mgr_ctx).json()["items"] == []
    assert client.get(f"/api/v1/leads/{l_emp2}", headers=mgr_ctx).status_code == 403

    # Check access-denied audit trail was logged.
    session_gen = db_session_manager.get_session()
    session = next(session_gen)
    try:
        denied = (
            session.query(AuditEventModel)
            .filter(
                AuditEventModel.organization_id == org_id,
                AuditEventModel.event_type == "crm.lead.access.denied",
            )
            .all()
        )
        assert len(denied) >= 1
    finally:
        session_gen.close()

    # Verify Employee 2 still sees l_emp2 + l_queue_a.
    assert {
        i["id"] for i in client.get("/api/v1/leads", headers=emp2_ctx).json()["items"]
    } == {l_emp2, l_queue_a}


def test_lead_tenant_isolation_cookie_csrf_and_db_constraints(
    client: TestClient, db_session_manager
) -> None:
    a_h = _register_and_login(client, "lead-ta@example.com", "Owner A")
    b_h = _register_and_login(client, "lead-tb@example.com", "Owner B")
    org_a = _create_org(client, a_h, "Org A")
    org_b = _create_org(client, b_h, "Org B")

    a_ctx = {**a_h, "X-Organization-ID": org_a}
    b_ctx = {**b_h, "X-Organization-ID": org_b}

    b_member_id = client.get(
        f"/api/v1/organizations/{org_b}/members", headers=b_ctx
    ).json()[0]["membership_id"]
    b_team_id = client.post(
        "/api/v1/teams", json={"name": "Beta Team"}, headers=b_ctx
    ).json()["id"]

    # Cross-tenant owner and team assignment rejected (422).
    assert (
        client.post(
            "/api/v1/leads",
            json={"first_name": "CrossOwner", "owner_membership_id": b_member_id},
            headers=a_ctx,
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/api/v1/leads",
            json={"first_name": "CrossTeam", "assigned_team_id": b_team_id},
            headers=a_ctx,
        ).status_code
        == 422
    )

    lead_b = client.post(
        "/api/v1/leads", json={"first_name": "BetaLead"}, headers=b_ctx
    ).json()
    lead_a = client.post(
        "/api/v1/leads", json={"first_name": "AlphaLead"}, headers=a_ctx
    ).json()

    # Cross-tenant read/update/archive/history/forged header denied.
    assert client.get(f"/api/v1/leads/{lead_b['id']}", headers=a_ctx).status_code == 404
    assert (
        client.patch(
            f"/api/v1/leads/{lead_b['id']}", json={"first_name": "Hack"}, headers=a_ctx
        ).status_code
        == 404
    )
    assert (
        client.post(
            f"/api/v1/leads/{lead_b['id']}/archive", headers=a_ctx
        ).status_code
        == 404
    )
    assert (
        client.get(
            f"/api/v1/leads/{lead_b['id']}/history", headers=a_ctx
        ).status_code
        == 404
    )
    assert (
        client.get(
            "/api/v1/leads", headers={**a_h, "X-Organization-ID": org_b}
        ).status_code
        == 403
    )

    # Cookie + CSRF + Origin validation on /api/v1/leads.
    login_cookie = client.post(
        "/api/v1/auth/login",
        json={"email": "lead-ta@example.com", "password": "StrongPass123!"},
        headers={"Origin": "http://localhost:3000"},
    )
    assert login_cookie.status_code == 200
    csrf_token = client.cookies.get("matrix_csrf_token")
    assert csrf_token

    assert (
        client.post(
            "/api/v1/leads",
            json={"first_name": "NoCsrf"},
            headers={"Origin": "http://localhost:3000", "X-Organization-ID": org_a},
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/api/v1/leads",
            json={"first_name": "EvilOrigin"},
            headers={
                "Origin": "https://evil.example",
                "X-CSRF-Token": csrf_token,
                "X-Organization-ID": org_a,
            },
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/api/v1/leads",
            json={"first_name": "CookieLead"},
            headers={
                "Origin": "http://localhost:3000",
                "X-CSRF-Token": csrf_token,
                "X-Organization-ID": org_a,
            },
        ).status_code
        == 201
    )

    # Direct DB FK & check constraints for leads and lead custom_field_values.
    lead_def = client.post(
        "/api/v1/custom-fields",
        json={
            "entity_type": "lead",
            "field_key": "lead_tag",
            "label": "Lead Tag",
            "field_type": "text",
        },
        headers=a_ctx,
    ).json()

    session_gen = db_session_manager.get_session()
    session = next(session_gen)
    try:
        bad_lead_owner = LeadModel(
            organization_id=org_a,
            first_name="CrossDbOwner",
            display_name="CrossDbOwner",
            owner_membership_id=b_member_id,
        )
        session.add(bad_lead_owner)
        with pytest.raises(IntegrityError):
            session.flush()
        session.rollback()

        bad_lead_team = LeadModel(
            organization_id=org_a,
            first_name="CrossDbTeam",
            display_name="CrossDbTeam",
            assigned_team_id=b_team_id,
        )
        session.add(bad_lead_team)
        with pytest.raises(IntegrityError):
            session.flush()
        session.rollback()

        # CheckConstraint & FK forbid wrong entity_type/null lead_id or cross-tenant lead_id.
        bad_cfv = CustomFieldValueModel(
            organization_id=org_a,
            field_definition_id=lead_def["id"],
            entity_type="lead",
            lead_id=lead_b["id"],
            value_text="cross-tenant-lead-id",
        )
        session.add(bad_cfv)
        with pytest.raises(IntegrityError):
            session.flush()
        session.rollback()

        bad_cfv_check = CustomFieldValueModel(
            organization_id=org_a,
            field_definition_id=lead_def["id"],
            entity_type="lead",
            account_id=lead_a["id"],
            lead_id=lead_a["id"],
            value_text="violates-exactly-one-target",
        )
        session.add(bad_cfv_check)
        with pytest.raises(IntegrityError):
            session.flush()
        session.rollback()
    finally:
        session_gen.close()


def test_lead_duplicate_prevention_normalization_tenant_scope_and_db_uniqueness(
    client: TestClient, db_session_manager
) -> None:
    a_h = _register_and_login(client, "dup-a@example.com", "Dup Owner A")
    b_h = _register_and_login(client, "dup-b@example.com", "Dup Owner B")
    org_a = _create_org(client, a_h, "Dup Org A")
    org_b = _create_org(client, b_h, "Dup Org B")
    a_ctx = {**a_h, "X-Organization-ID": org_a}
    b_ctx = {**b_h, "X-Organization-ID": org_b}

    # First active lead with normalized email.
    first = client.post(
        "/api/v1/leads",
        json={"first_name": "Alice", "email": "  Alice@Acme.COM  "},
        headers=a_ctx,
    )
    assert first.status_code == 201
    assert first.json()["email"] == "alice@acme.com"

    # Case/whitespace variant in same tenant is rejected (no silent merge).
    dup = client.post(
        "/api/v1/leads",
        json={"first_name": "Alice Two", "email": "alice@acme.com"},
        headers=a_ctx,
    )
    assert dup.status_code == 409

    # Non-matching leads (distinct email and null email) succeed in same tenant.
    other = client.post(
        "/api/v1/leads",
        json={"first_name": "Bob", "email": "bob@acme.com"},
        headers=a_ctx,
    )
    assert other.status_code == 201
    assert (
        client.post("/api/v1/leads", json={"first_name": "NoEmail1"}, headers=a_ctx).status_code
        == 201
    )
    assert (
        client.post("/api/v1/leads", json={"first_name": "NoEmail2"}, headers=a_ctx).status_code
        == 201
    )

    # Updating another active lead's email to an existing active email is rejected (409).
    assert (
        client.patch(
            f"/api/v1/leads/{other.json()['id']}",
            json={"email": "ALICE@acme.com"},
            headers=a_ctx,
        ).status_code
        == 409
    )

    # Identical email is permitted in a separate tenant (strict tenant scoping).
    tenant_b_same = client.post(
        "/api/v1/leads",
        json={"first_name": "Alice B", "email": "alice@acme.com"},
        headers=b_ctx,
    )
    assert tenant_b_same.status_code == 201

    # Archiving the first active lead frees the email for a new active lead in Tenant A.
    assert (
        client.post(
            f"/api/v1/leads/{first.json()['id']}/archive", headers=a_ctx
        ).status_code
        == 200
    )
    recreated = client.post(
        "/api/v1/leads",
        json={"first_name": "Alice Reopened", "email": "alice@acme.com"},
        headers=a_ctx,
    )
    assert recreated.status_code == 201

    # Direct DB insert verifies ix_leads_org_active_email prevents concurrent duplicates.
    session_gen = db_session_manager.get_session()
    session = next(session_gen)
    try:
        db_dup = LeadModel(
            organization_id=org_a,
            first_name="Race",
            display_name="Race",
            email="alice@acme.com",
            status="active",
        )
        session.add(db_dup)
        with pytest.raises(IntegrityError):
            session.flush()
        session.rollback()
    finally:
        session_gen.close()


def test_composite_fk_no_action_prevents_nulling_organization_id_on_delete(
    client: TestClient, db_session_manager
) -> None:
    owner_h = _register_and_login(client, "fk-owner@example.com", "FK Owner")
    org_id = _create_org(client, owner_h, "FK Safety Org")
    ctx = {**owner_h, "X-Organization-ID": org_id}

    owner_mid = client.get(
        f"/api/v1/organizations/{org_id}/members", headers=ctx
    ).json()[0]["membership_id"]
    team_id = client.post("/api/v1/teams", json={"name": "FK Team"}, headers=ctx).json()["id"]

    lead = client.post(
        "/api/v1/leads",
        json={"first_name": "FK Lead", "owner_membership_id": owner_mid, "assigned_team_id": team_id},
        headers=ctx,
    ).json()
    acc = client.post(
        "/api/v1/accounts",
        json={"name": "FK Account", "owner_membership_id": owner_mid},
        headers=ctx,
    ).json()
    contact = client.post(
        "/api/v1/contacts",
        json={"first_name": "FK Contact", "owner_membership_id": owner_mid},
        headers=ctx,
    ).json()

    session_gen = db_session_manager.get_session()
    session = next(session_gen)
    try:
        # Deleting a referenced team or membership raises IntegrityError (NO ACTION),
        # rather than attempting ON DELETE SET NULL on NOT NULL organization_id.
        team_row = session.get(TeamModel, team_id)
        assert team_row is not None
        session.delete(team_row)
        with pytest.raises(IntegrityError):
            session.flush()
        session.rollback()

        mem_row = session.get(OrganizationMembershipModel, owner_mid)
        assert mem_row is not None
        session.delete(mem_row)
        with pytest.raises(IntegrityError):
            session.flush()
        session.rollback()

        # After clearing child FK references explicitly, team delete succeeds safely
        # while Lead organization_id remains intact.
        lead_row = session.get(LeadModel, lead["id"])
        assert lead_row is not None
        lead_row.assigned_team_id = None
        session.flush()
        team_row = session.get(TeamModel, team_id)
        session.delete(team_row)
        session.flush()
        session.refresh(lead_row)
        assert lead_row.organization_id == org_id
        assert lead_row.assigned_team_id is None

        # Clear remaining owner references and verify parent organization delete cascades cleanly.
        lead_row.owner_membership_id = None
        acc_row = session.get(AccountModel, acc["id"])
        contact_row = session.get(ContactModel, contact["id"])
        assert acc_row is not None and contact_row is not None
        acc_row.owner_membership_id = None
        contact_row.owner_membership_id = None
        session.flush()

        org_row = session.get(OrganizationModel, org_id)
        assert org_row is not None
        session.delete(org_row)
        session.flush()
        session.expire_all()
        assert session.get(LeadModel, lead["id"]) is None
    finally:
        session_gen.close()


def test_lead_authorization_roles_supervisor_auditor_and_read_only_scoping(
    client: TestClient, db_session_manager
) -> None:
    owner_h = _register_and_login(client, "role-owner@example.com", "Role Owner")
    admin_h = _register_and_login(client, "role-admin@example.com", "Role Admin")
    emp_h = _register_and_login(client, "role-emp@example.com", "Role Employee")
    sup_h = _register_and_login(client, "role-sup@example.com", "Role Supervisor")
    aud_h = _register_and_login(client, "role-aud@example.com", "Role Auditor")
    other_aud_h = _register_and_login(client, "role-aud-other@example.com", "Other Auditor")
    org_id = _create_org(client, owner_h, "Roles Matrix Org")
    other_org_id = _create_org(client, other_aud_h, "Other Org Matrix")

    owner_ctx = {**owner_h, "X-Organization-ID": org_id}
    admin_ctx = {**admin_h, "X-Organization-ID": org_id}
    sup_ctx = {**sup_h, "X-Organization-ID": org_id}
    aud_ctx = {**aud_h, "X-Organization-ID": org_id}
    other_aud_cross_ctx = {**other_aud_h, "X-Organization-ID": org_id}

    admin_member = client.post(
        f"/api/v1/organizations/{org_id}/members",
        json={"email": "role-admin@example.com", "role_code": "admin"},
        headers=owner_ctx,
    ).json()
    admin_mid = admin_member["membership_id"]
    emp_member = client.post(
        f"/api/v1/organizations/{org_id}/members",
        json={"email": "role-emp@example.com", "role_code": "employee"},
        headers=owner_ctx,
    ).json()
    emp_mid = emp_member["membership_id"]

    sup_add = client.post(
        f"/api/v1/organizations/{org_id}/members",
        json={"email": "role-sup@example.com", "role_code": "supervisor"},
        headers=owner_ctx,
    )
    assert sup_add.status_code == 201
    sup_mid = sup_add.json()["membership_id"]

    aud_add = client.post(
        f"/api/v1/organizations/{org_id}/members",
        json={"email": "role-aud@example.com", "role_code": "auditor"},
        headers=owner_ctx,
    )
    assert aud_add.status_code == 201

    team_a = client.post("/api/v1/teams", json={"name": "Role Team A"}, headers=owner_ctx).json()
    team_b = client.post("/api/v1/teams", json={"name": "Role Team B"}, headers=owner_ctx).json()
    assert (
        client.post(
            f"/api/v1/teams/{team_a['id']}/members",
            json={"membership_id": emp_mid},
            headers=owner_ctx,
        ).status_code
        == 201
    )

    lead_a = client.post(
        "/api/v1/leads",
        json={"first_name": "ScopeLeadA", "owner_membership_id": emp_mid, "assigned_team_id": team_a["id"]},
        headers=owner_ctx,
    ).json()
    lead_b = client.post(
        "/api/v1/leads",
        json={"first_name": "ScopeLeadB", "owner_membership_id": admin_mid, "assigned_team_id": team_b["id"]},
        headers=owner_ctx,
    ).json()
    lead_global_unassigned = client.post(
        "/api/v1/leads",
        json={"first_name": "ScopeGlobalUnassigned", "owner_membership_id": None, "assigned_team_id": None},
        headers=owner_ctx,
    ).json()
    lead_team_a_unassigned = client.post(
        "/api/v1/leads",
        json={"first_name": "ScopeTeamAUnassigned", "owner_membership_id": None, "assigned_team_id": team_a["id"]},
        headers=owner_ctx,
    ).json()
    acc = client.post("/api/v1/accounts", json={"name": "Audit Scope Account"}, headers=owner_ctx).json()
    contact = client.post("/api/v1/contacts", json={"first_name": "Audit", "last_name": "Contact"}, headers=owner_ctx).json()

    # Admin has org-wide create, read, update, assign, and archive access.
    assert len(client.get("/api/v1/leads", headers=admin_ctx).json()["items"]) == 4
    assert (
        client.patch(
            f"/api/v1/leads/{lead_a['id']}",
            json={"lead_status": "contacted", "assigned_team_id": team_a["id"]},
            headers=admin_ctx,
        ).status_code
        == 200
    )

    # Unconfigured / bogus role strings still fail closed with empty permissions and 422.
    for unconfigured in ("read_only", "unknown_role"):
        assert permissions_for_role(unconfigured) == frozenset()
        assert (
            client.post(
                f"/api/v1/organizations/{org_id}/members",
                json={"email": "role-emp@example.com", "role_code": unconfigured},
                headers=owner_ctx,
            ).status_code
            == 422
        )

    # Supervisor with NO active team membership fails closed completely.
    assert client.get("/api/v1/leads", headers=sup_ctx).json()["items"] == []
    assert client.get(f"/api/v1/leads/{lead_a['id']}", headers=sup_ctx).status_code == 403
    assert client.get(f"/api/v1/leads/{lead_global_unassigned['id']}", headers=sup_ctx).status_code == 403

    # Assign Supervisor to Team A: sees Team A assigned + Team A unassigned queue,
    # NEVER Team B or globally unassigned Leads.
    sup_tm = client.post(
        f"/api/v1/teams/{team_a['id']}/members",
        json={"membership_id": sup_mid},
        headers=owner_ctx,
    )
    assert sup_tm.status_code == 201

    sup_lead_ids = {i["id"] for i in client.get("/api/v1/leads", headers=sup_ctx).json()["items"]}
    assert sup_lead_ids == {lead_a["id"], lead_team_a_unassigned["id"]}
    assert client.get(f"/api/v1/leads/{lead_a['id']}", headers=sup_ctx).status_code == 200
    assert client.get(f"/api/v1/leads/{lead_b['id']}", headers=sup_ctx).status_code == 403
    assert client.get(f"/api/v1/leads/{lead_global_unassigned['id']}", headers=sup_ctx).status_code == 403

    # Supervisor has ZERO CRM mutations, ZERO team/org admin, ZERO duplicate-rules, ZERO audit log access.
    assert client.post("/api/v1/leads", json={"first_name": "BlockedSup"}, headers=sup_ctx).status_code == 403
    assert (
        client.patch(
            f"/api/v1/leads/{lead_a['id']}", json={"lead_status": "qualified"}, headers=sup_ctx
        ).status_code
        == 403
    )
    assert client.post(f"/api/v1/leads/{lead_a['id']}/archive", headers=sup_ctx).status_code == 403
    assert client.post("/api/v1/accounts", json={"name": "BlockedSupAcc"}, headers=sup_ctx).status_code == 403
    assert client.post("/api/v1/contacts", json={"first_name": "BlockedSupCon"}, headers=sup_ctx).status_code == 403
    assert client.post("/api/v1/teams", json={"name": "BlockedSupTeam"}, headers=sup_ctx).status_code == 403
    assert client.get(f"/api/v1/organizations/{org_id}/audit-events", headers=sup_ctx).status_code == 403
    assert client.get(f"/api/v1/organizations/{org_id}/duplicate-rules", headers=sup_ctx).status_code == 403
    assert (
        client.patch(
            f"/api/v1/organizations/{org_id}/duplicate-rules",
            json={"rules": [{"entity_type": "lead", "match_field": "phone", "is_enabled": True}]},
            headers=sup_ctx,
        ).status_code
        == 403
    )

    # Deactivating Team A immediately revokes Supervisor visibility; reactivating restores it.
    assert (
        client.patch(
            f"/api/v1/teams/{team_a['id']}",
            json={"status": "inactive"},
            headers=owner_ctx,
        ).status_code
        == 200
    )
    assert client.get("/api/v1/leads", headers=sup_ctx).json()["items"] == []
    assert client.get(f"/api/v1/leads/{lead_a['id']}", headers=sup_ctx).status_code == 403
    assert (
        client.patch(
            f"/api/v1/teams/{team_a['id']}",
            json={"status": "active"},
            headers=owner_ctx,
        ).status_code
        == 200
    )
    assert {i["id"] for i in client.get("/api/v1/leads", headers=sup_ctx).json()["items"]} == {
        lead_a["id"],
        lead_team_a_unassigned["id"],
    }

    # Removing Supervisor from Team A immediately revokes Team A visibility.
    assert (
        client.delete(
            f"/api/v1/teams/{team_a['id']}/members/{sup_mid}", headers=owner_ctx
        ).status_code
        == 204
    )
    assert client.get("/api/v1/leads", headers=sup_ctx).json()["items"] == []
    assert client.get(f"/api/v1/leads/{lead_a['id']}", headers=sup_ctx).status_code == 403

    # Auditor has org-wide CRM read + custom fields + redacted org audit log read, ZERO mutations/config.
    aud_leads = client.get("/api/v1/leads", headers=aud_ctx)
    assert aud_leads.status_code == 200
    assert len(aud_leads.json()["items"]) == 4
    assert client.get(f"/api/v1/accounts/{acc['id']}", headers=aud_ctx).status_code == 200
    assert client.get(f"/api/v1/contacts/{contact['id']}", headers=aud_ctx).status_code == 200
    assert client.get("/api/v1/custom-fields", headers=aud_ctx).status_code == 200

    aud_events = client.get(f"/api/v1/organizations/{org_id}/audit-events", headers=aud_ctx)
    assert aud_events.status_code == 200
    assert aud_events.json()["total"] >= 1

    # Auditor cannot mutate any CRM record, org, team, or duplicate rule, nor cross into another tenant.
    assert client.post("/api/v1/leads", json={"first_name": "BlockedAud"}, headers=aud_ctx).status_code == 403
    assert (
        client.patch(
            f"/api/v1/leads/{lead_a['id']}", json={"lead_status": "qualified"}, headers=aud_ctx
        ).status_code
        == 403
    )
    assert client.post(f"/api/v1/leads/{lead_a['id']}/archive", headers=aud_ctx).status_code == 403
    assert client.post("/api/v1/accounts", json={"name": "BlockedAudAcc"}, headers=aud_ctx).status_code == 403
    assert client.post("/api/v1/contacts", json={"first_name": "BlockedAudCon"}, headers=aud_ctx).status_code == 403
    assert client.post("/api/v1/teams", json={"name": "BlockedAudTeam"}, headers=aud_ctx).status_code == 403
    assert client.get(f"/api/v1/organizations/{org_id}/duplicate-rules", headers=aud_ctx).status_code == 403
    assert (
        client.patch(
            f"/api/v1/organizations/{org_id}/duplicate-rules",
            json={"rules": [{"entity_type": "lead", "match_field": "phone", "is_enabled": True}]},
            headers=aud_ctx,
        ).status_code
        == 403
    )
    assert client.get(f"/api/v1/organizations/{org_id}/audit-events", headers=other_aud_cross_ctx).status_code == 403
    assert other_org_id != org_id

    # Confirm employee still cannot archive even within own team scope.
    emp_ctx = {**emp_h, "X-Organization-ID": org_id}
    assert (
        client.post(f"/api/v1/leads/{lead_a['id']}/archive", headers=emp_ctx).status_code
        == 403
    )
    assert client.get(f"/api/v1/organizations/{org_id}/audit-events", headers=emp_ctx).status_code == 403
    assert client.get(f"/api/v1/organizations/{org_id}/duplicate-rules", headers=emp_ctx).status_code == 403


def test_unassigned_lead_visibility_rules_and_fail_closed_boundaries(
    client: TestClient, db_session_manager
) -> None:
    owner_h = _register_and_login(client, "un-owner@example.com", "Unassigned Owner")
    mgr_h = _register_and_login(client, "un-mgr@example.com", "Team A Manager")
    emp_a_h = _register_and_login(client, "un-empa@example.com", "Team A Rep")
    emp_b_h = _register_and_login(client, "un-empb@example.com", "Team B Rep")
    emp_none_h = _register_and_login(client, "un-none@example.com", "No Team Rep")

    org_id = _create_org(client, owner_h, "Unassigned Scope Org")
    owner_ctx = {**owner_h, "X-Organization-ID": org_id}
    mgr_ctx = {**mgr_h, "X-Organization-ID": org_id}
    emp_a_ctx = {**emp_a_h, "X-Organization-ID": org_id}
    emp_b_ctx = {**emp_b_h, "X-Organization-ID": org_id}
    emp_none_ctx = {**emp_none_h, "X-Organization-ID": org_id}

    mgr_mid = client.post(
        f"/api/v1/organizations/{org_id}/members",
        json={"email": "un-mgr@example.com", "role_code": "manager"},
        headers=owner_ctx,
    ).json()["membership_id"]
    emp_a_mid = client.post(
        f"/api/v1/organizations/{org_id}/members",
        json={"email": "un-empa@example.com", "role_code": "employee"},
        headers=owner_ctx,
    ).json()["membership_id"]
    emp_b_mid = client.post(
        f"/api/v1/organizations/{org_id}/members",
        json={"email": "un-empb@example.com", "role_code": "employee"},
        headers=owner_ctx,
    ).json()["membership_id"]
    client.post(
        f"/api/v1/organizations/{org_id}/members",
        json={"email": "un-none@example.com", "role_code": "employee"},
        headers=owner_ctx,
    )

    team_a = client.post("/api/v1/teams", json={"name": "Queue A"}, headers=owner_ctx).json()
    team_b = client.post("/api/v1/teams", json={"name": "Queue B"}, headers=owner_ctx).json()
    client.post(
        f"/api/v1/teams/{team_a['id']}/members",
        json={"membership_id": mgr_mid},
        headers=owner_ctx,
    )
    client.post(
        f"/api/v1/teams/{team_a['id']}/members",
        json={"membership_id": emp_a_mid},
        headers=owner_ctx,
    )
    client.post(
        f"/api/v1/teams/{team_b['id']}/members",
        json={"membership_id": emp_b_mid},
        headers=owner_ctx,
    )

    # Create three unassigned leads (owner_membership_id=None):
    # 1) Global unassigned (team=None), 2) Queue A unassigned, 3) Queue B unassigned.
    global_unassigned = client.post(
        "/api/v1/leads",
        json={
            "first_name": "GlobalUnassigned",
            "owner_membership_id": None,
            "assigned_team_id": None,
        },
        headers=owner_ctx,
    ).json()["id"]
    queue_a_unassigned = client.post(
        "/api/v1/leads",
        json={
            "first_name": "QueueAUnassigned",
            "owner_membership_id": None,
            "assigned_team_id": team_a["id"],
        },
        headers=owner_ctx,
    ).json()["id"]
    queue_b_unassigned = client.post(
        "/api/v1/leads",
        json={
            "first_name": "QueueBUnassigned",
            "owner_membership_id": None,
            "assigned_team_id": team_b["id"],
        },
        headers=owner_ctx,
    ).json()["id"]

    # Owner sees all 3 unassigned leads.
    assert {
        i["id"] for i in client.get("/api/v1/leads", headers=owner_ctx).json()["items"]
    } == {global_unassigned, queue_a_unassigned, queue_b_unassigned}

    # Employee with no team sees NONE of the org's unassigned leads.
    assert client.get("/api/v1/leads", headers=emp_none_ctx).json()["items"] == []
    assert client.get(f"/api/v1/leads/{global_unassigned}", headers=emp_none_ctx).status_code == 403
    assert client.get(f"/api/v1/leads/{queue_a_unassigned}", headers=emp_none_ctx).status_code == 403

    # Team A Manager and Team A Employee see ONLY Queue A unassigned (never global or Queue B).
    assert {
        i["id"] for i in client.get("/api/v1/leads", headers=mgr_ctx).json()["items"]
    } == {queue_a_unassigned}
    assert {
        i["id"] for i in client.get("/api/v1/leads", headers=emp_a_ctx).json()["items"]
    } == {queue_a_unassigned}
    assert client.get(f"/api/v1/leads/{global_unassigned}", headers=mgr_ctx).status_code == 403
    assert client.get(f"/api/v1/leads/{global_unassigned}", headers=emp_a_ctx).status_code == 403
    assert client.get(f"/api/v1/leads/{queue_b_unassigned}", headers=emp_a_ctx).status_code == 403

    # Team B Employee sees ONLY Queue B unassigned.
    assert {
        i["id"] for i in client.get("/api/v1/leads", headers=emp_b_ctx).json()["items"]
    } == {queue_b_unassigned}

    # Deactivating Team A immediately removes Queue A visibility for Employee A & Manager.
    assert (
        client.patch(
            f"/api/v1/teams/{team_a['id']}",
            json={"status": "inactive"},
            headers=owner_ctx,
        ).status_code
        == 200
    )
    assert client.get("/api/v1/leads", headers=emp_a_ctx).json()["items"] == []
    assert client.get(f"/api/v1/leads/{queue_a_unassigned}", headers=emp_a_ctx).status_code == 403
    assert client.get("/api/v1/leads", headers=mgr_ctx).json()["items"] == []

    # Reactivate Team A: Team A Employee can update & claim unassigned Team A lead for self,
    # but CANNOT assign it to peer/other member.
    client.patch(
        f"/api/v1/teams/{team_a['id']}",
        json={"status": "active"},
        headers=owner_ctx,
    )
    assert (
        client.patch(
            f"/api/v1/leads/{queue_a_unassigned}",
            json={"owner_membership_id": emp_b_mid},
            headers=emp_a_ctx,
        ).status_code
        == 403
    )
    claimed = client.patch(
        f"/api/v1/leads/{queue_a_unassigned}",
        json={"owner_membership_id": emp_a_mid, "lead_status": "contacted"},
        headers=emp_a_ctx,
    )
    assert claimed.status_code == 200
    assert claimed.json()["owner_membership_id"] == emp_a_mid

    # Missing membership_id in TenantContext fails closed on list & get.
    session_gen = db_session_manager.get_session()
    session = next(session_gen)
    try:
        missing_mem_ctx = TenantContext(
            organization_id=org_id,
            membership_id=None,
            role_code="employee",
            permissions=permissions_for_role("employee"),
        )
        items, total = LeadService(session).list_leads(missing_mem_ctx)
        assert items == [] and total == 0
    finally:
        session_gen.close()


def test_lead_configurable_duplicate_rules_and_concurrency(
    client: TestClient, db_session_manager
) -> None:
    owner_h = _register_and_login(client, "dup-owner@example.com", "Dup Owner")
    mgr_h = _register_and_login(client, "dup-mgr@example.com", "Dup Manager")
    other_h = _register_and_login(client, "dup-other@example.com", "Other Tenant")
    org_a = _create_org(client, owner_h, "Dup Tenant A")
    org_b = _create_org(client, other_h, "Dup Tenant B")

    owner_ctx = {**owner_h, "X-Organization-ID": org_a}
    mgr_ctx = {**mgr_h, "X-Organization-ID": org_a}
    other_ctx = {**other_h, "X-Organization-ID": org_b}

    assert (
        client.post(
            f"/api/v1/organizations/{org_a}/members",
            json={"email": "dup-mgr@example.com", "role_code": "manager"},
            headers=owner_ctx,
        ).status_code
        == 201
    )

    # Default rules for Lead: email=True (mandatory), phone=False.
    rules_resp = client.get(f"/api/v1/organizations/{org_a}/duplicate-rules", headers=owner_ctx)
    assert rules_resp.status_code == 200
    by_key = {(r["entity_type"], r["match_field"]): r for r in rules_resp.json()["rules"]}
    assert by_key[("lead", "email")]["is_enabled"] is True
    assert by_key[("lead", "email")]["is_mandatory"] is True
    assert by_key[("lead", "phone")]["is_enabled"] is False

    # Manager cannot read or configure duplicate rules.
    assert client.get(f"/api/v1/organizations/{org_a}/duplicate-rules", headers=mgr_ctx).status_code == 403
    assert (
        client.patch(
            f"/api/v1/organizations/{org_a}/duplicate-rules",
            json={"rules": [{"entity_type": "lead", "match_field": "phone", "is_enabled": True}]},
            headers=mgr_ctx,
        ).status_code
        == 403
    )

    # Shared phone number IS allowed while lead.phone rule is disabled by default.
    l1 = client.post(
        "/api/v1/leads",
        json={"first_name": "SharedPhone1", "email": "sp1@example.com", "phone": "+1 (555) 234-5678"},
        headers=owner_ctx,
    )
    assert l1.status_code == 201
    l2 = client.post(
        "/api/v1/leads",
        json={"first_name": "SharedPhone2", "email": "sp2@example.com", "phone": "1-555-234-5678"},
        headers=owner_ctx,
    )
    assert l2.status_code == 201

    # Invalid / baseline-disabling rule configs are rejected with 422.
    assert (
        client.patch(
            f"/api/v1/organizations/{org_a}/duplicate-rules",
            json={"rules": [{"entity_type": "lead", "match_field": "email", "is_enabled": False}]},
            headers=owner_ctx,
        ).status_code
        == 422
    )
    assert (
        client.patch(
            f"/api/v1/organizations/{org_a}/duplicate-rules",
            json={"rules": [{"entity_type": "lead", "match_field": "ssn", "is_enabled": True}]},
            headers=owner_ctx,
        ).status_code
        == 422
    )

    # Enable lead.phone rule.
    enabled = client.patch(
        f"/api/v1/organizations/{org_a}/duplicate-rules",
        json={"rules": [{"entity_type": "lead", "match_field": "phone", "is_enabled": True}]},
        headers=owner_ctx,
    )
    assert enabled.status_code == 200
    assert {
        (r["entity_type"], r["match_field"]): r["is_enabled"] for r in enabled.json()["rules"]
    }[("lead", "phone")] is True

    # Unrelated update on pre-existing Lead l2 still succeeds without failing on its unchanged phone.
    assert (
        client.patch(
            f"/api/v1/leads/{l2.json()['id']}",
            json={"company_name": "Updated Corp"},
            headers=owner_ctx,
        ).status_code
        == 200
    )

    # Creating a new Lead with matching normalized phone now returns 409 DUPLICATE_RECORD.
    dup_phone = client.post(
        "/api/v1/leads",
        json={"first_name": "BlockedPhone", "email": "bp@example.com", "phone": "15552345678"},
        headers=owner_ctx,
    )
    assert dup_phone.status_code == 409
    assert dup_phone.json()["error"]["code"] == "DUPLICATE_RECORD"
    assert dup_phone.json()["error"]["details"] == {"entity_type": "lead", "match_field": "phone"}

    # Updating l2's phone to a new distinct number works, then updating it back to l1's phone fails 409.
    assert (
        client.patch(
            f"/api/v1/leads/{l2.json()['id']}",
            json={"phone": "+1 555 999 0000"},
            headers=owner_ctx,
        ).status_code
        == 200
    )
    dup_update = client.patch(
        f"/api/v1/leads/{l2.json()['id']}",
        json={"phone": "+1-555-234-5678"},
        headers=owner_ctx,
    )
    assert dup_update.status_code == 409
    assert dup_update.json()["error"]["details"] == {"entity_type": "lead", "match_field": "phone"}

    # Tenant B is completely unaffected by Tenant A's rule or phone number.
    assert (
        client.post(
            "/api/v1/leads",
            json={"first_name": "TenantBLead", "email": "tb@example.com", "phone": "+1 (555) 234-5678"},
            headers=other_ctx,
        ).status_code
        == 201
    )

    # Archiving l1 frees both its email and normalized phone for a new active Lead.
    assert client.post(f"/api/v1/leads/{l1.json()['id']}/archive", headers=owner_ctx).status_code == 200
    recreated = client.post(
        "/api/v1/leads",
        json={"first_name": "ReopenedPhone", "email": "sp1@example.com", "phone": "1-555-234-5678"},
        headers=owner_ctx,
    )
    assert recreated.status_code == 201

    # Simulated concurrent duplicate insert hitting DB IntegrityError maps cleanly to 409 DUPLICATE_RECORD.
    session_gen = db_session_manager.get_session()
    session = next(session_gen)
    try:
        from unittest.mock import patch

        members = client.get(f"/api/v1/organizations/{org_a}/members", headers=owner_ctx).json()
        owner_member = next(m for m in members if m["role_code"] == "owner")
        svc = LeadService(session)
        ctx = TenantContext(
            organization_id=org_a,
            membership_id=owner_member["membership_id"],
            role_code="owner",
            permissions=permissions_for_role("owner"),
        )
        with patch.object(svc._crm, "get_active_lead_by_email", return_value=None):
            with pytest.raises(ConflictError) as exc_info:
                svc.create_lead(
                    ctx,
                    actor_user_id=owner_member["user_id"],
                    correlation_id="race-test",
                    first_name="RaceLead",
                    email="sp1@example.com",
                )
            assert exc_info.value.code == "DUPLICATE_RECORD"
            assert exc_info.value.details == {"entity_type": "lead", "match_field": "email"}
    finally:
        session_gen.close()

    # Audit log captures rule update.
    audit_resp = client.get(
        f"/api/v1/organizations/{org_a}/audit-events?event_type=crm.duplicate_rule.updated",
        headers=owner_ctx,
    )
    assert audit_resp.status_code == 200
    assert audit_resp.json()["total"] >= 1


def test_slice2b1_supervisor_crm_read_paths_and_cross_team_boundaries(
    client: TestClient,
) -> None:
    owner_h = _register_and_login(client, "sup2b1-owner@example.com", "Owner")
    emp_h = _register_and_login(client, "sup2b1-emp@example.com", "MultiTeam Rep")
    admin_h = _register_and_login(client, "sup2b1-admin@example.com", "Admin")
    sup_h = _register_and_login(client, "sup2b1-sup@example.com", "Supervisor")
    org_id = _create_org(client, owner_h, "Supervisor Boundary Org")

    owner_ctx = {**owner_h, "X-Organization-ID": org_id}
    sup_ctx = {**sup_h, "X-Organization-ID": org_id}

    emp_mid = client.post(
        f"/api/v1/organizations/{org_id}/members",
        json={"email": "sup2b1-emp@example.com", "role_code": "employee"},
        headers=owner_ctx,
    ).json()["membership_id"]
    admin_mid = client.post(
        f"/api/v1/organizations/{org_id}/members",
        json={"email": "sup2b1-admin@example.com", "role_code": "admin"},
        headers=owner_ctx,
    ).json()["membership_id"]
    sup_mid = client.post(
        f"/api/v1/organizations/{org_id}/members",
        json={"email": "sup2b1-sup@example.com", "role_code": "supervisor"},
        headers=owner_ctx,
    ).json()["membership_id"]

    team_a = client.post("/api/v1/teams", json={"name": "Sup Team A"}, headers=owner_ctx).json()
    team_b = client.post("/api/v1/teams", json={"name": "Sup Team B"}, headers=owner_ctx).json()

    # Employee belongs to BOTH Team A and Team B; Supervisor belongs ONLY to Team A.
    client.post(f"/api/v1/teams/{team_a['id']}/members", json={"membership_id": emp_mid}, headers=owner_ctx)
    client.post(f"/api/v1/teams/{team_b['id']}/members", json={"membership_id": emp_mid}, headers=owner_ctx)
    client.post(f"/api/v1/teams/{team_a['id']}/members", json={"membership_id": sup_mid}, headers=owner_ctx)

    # Custom fields on Lead, Account, Contact.
    for entity, key in (("lead", "sup_lead_tag"), ("account", "sup_acc_tag"), ("contact", "sup_con_tag")):
        assert (
            client.post(
                "/api/v1/custom-fields",
                json={"entity_type": entity, "field_key": key, "label": key, "field_type": "text"},
                headers=owner_ctx,
            ).status_code
            == 201
        )

    lead_a = client.post(
        "/api/v1/leads",
        json={
            "first_name": "AlphaVisible",
            "owner_membership_id": emp_mid,
            "assigned_team_id": team_a["id"],
            "custom_fields": {"sup_lead_tag": "visible-a"},
        },
        headers=owner_ctx,
    ).json()
    lead_a_unassigned = client.post(
        "/api/v1/leads",
        json={
            "first_name": "AlphaQueue",
            "owner_membership_id": None,
            "assigned_team_id": team_a["id"],
        },
        headers=owner_ctx,
    ).json()
    # Cross-team Lead: owned by Team A member `emp_mid`, but explicitly assigned to `team_b`.
    lead_cross_team = client.post(
        "/api/v1/leads",
        json={
            "first_name": "CrossTeamSecret",
            "owner_membership_id": emp_mid,
            "assigned_team_id": team_b["id"],
            "custom_fields": {"sup_lead_tag": "secret-b"},
        },
        headers=owner_ctx,
    ).json()
    lead_team_b = client.post(
        "/api/v1/leads",
        json={"first_name": "BetaSecret", "owner_membership_id": admin_mid, "assigned_team_id": team_b["id"]},
        headers=owner_ctx,
    ).json()
    lead_global_unassigned = client.post(
        "/api/v1/leads",
        json={"first_name": "GlobalUnassignedSecret", "owner_membership_id": None, "assigned_team_id": None},
        headers=owner_ctx,
    ).json()

    acc = client.post(
        "/api/v1/accounts",
        json={"name": "SupervisorHiddenAccount", "custom_fields": {"sup_acc_tag": "hidden-acc"}},
        headers=owner_ctx,
    ).json()
    contact = client.post(
        "/api/v1/contacts",
        json={"first_name": "SupervisorHidden", "last_name": "Contact", "custom_fields": {"sup_con_tag": "hidden-con"}},
        headers=owner_ctx,
    ).json()
    client.post(
        f"/api/v1/accounts/{acc['id']}/contacts",
        json={"contact_id": contact["id"], "job_title": "Director", "is_primary": True},
        headers=owner_ctx,
    )

    # 1) Lead list, search, detail, and history: Supervisor sees ONLY Team A leads & Team A unassigned queue.
    visible_leads = client.get("/api/v1/leads", headers=sup_ctx)
    assert visible_leads.status_code == 200
    assert {i["id"] for i in visible_leads.json()["items"]} == {lead_a["id"], lead_a_unassigned["id"]}

    assert client.get("/api/v1/leads?search=CrossTeamSecret", headers=sup_ctx).json()["items"] == []
    assert client.get("/api/v1/leads?search=GlobalUnassignedSecret", headers=sup_ctx).json()["items"] == []
    assert client.get(f"/api/v1/leads/{lead_a['id']}", headers=sup_ctx).json()["custom_fields"] == {"sup_lead_tag": "visible-a"}
    assert client.get(f"/api/v1/leads/{lead_a['id']}/history", headers=sup_ctx).status_code == 200

    for forbidden_lead_id in (lead_cross_team["id"], lead_team_b["id"], lead_global_unassigned["id"]):
        assert client.get(f"/api/v1/leads/{forbidden_lead_id}", headers=sup_ctx).status_code == 403
        assert client.get(f"/api/v1/leads/{forbidden_lead_id}/history", headers=sup_ctx).status_code == 403

    # 2) Accounts, Contacts, Account-Contact links, and their custom fields fail closed (403).
    assert client.get("/api/v1/accounts", headers=sup_ctx).status_code == 403
    assert client.get("/api/v1/accounts?search=SupervisorHiddenAccount", headers=sup_ctx).status_code == 403
    assert client.get(f"/api/v1/accounts/{acc['id']}", headers=sup_ctx).status_code == 403
    assert client.get(f"/api/v1/accounts/{acc['id']}/contacts", headers=sup_ctx).status_code == 403
    assert client.get("/api/v1/contacts", headers=sup_ctx).status_code == 403
    assert client.get("/api/v1/contacts?search=SupervisorHidden", headers=sup_ctx).status_code == 403
    assert client.get(f"/api/v1/contacts/{contact['id']}", headers=sup_ctx).status_code == 403
    assert client.get(f"/api/v1/contacts/{contact['id']}/accounts", headers=sup_ctx).status_code == 403

    # 3) Inactive team immediately revokes Supervisor's Lead read & history access; reactivating restores it.
    assert client.patch(f"/api/v1/teams/{team_a['id']}", json={"status": "inactive"}, headers=owner_ctx).status_code == 200
    assert client.get("/api/v1/leads", headers=sup_ctx).json()["items"] == []
    assert client.get(f"/api/v1/leads/{lead_a['id']}", headers=sup_ctx).status_code == 403
    assert client.get(f"/api/v1/leads/{lead_a['id']}/history", headers=sup_ctx).status_code == 403
    assert client.patch(f"/api/v1/teams/{team_a['id']}", json={"status": "active"}, headers=owner_ctx).status_code == 200
    assert len(client.get("/api/v1/leads", headers=sup_ctx).json()["items"]) == 2

    # 4) Removed membership revokes all access immediately.
    assert client.delete(f"/api/v1/teams/{team_a['id']}/members/{sup_mid}", headers=owner_ctx).status_code == 204
    assert client.get("/api/v1/leads", headers=sup_ctx).json()["items"] == []
    assert client.get(f"/api/v1/leads/{lead_a['id']}", headers=sup_ctx).status_code == 403

    # 5) Organization membership administration & list remain denied to Supervisor.
    assert client.get(f"/api/v1/organizations/{org_id}/members", headers=sup_ctx).status_code == 403
    assert (
        client.post(
            f"/api/v1/organizations/{org_id}/members",
            json={"email": "sup2b1-admin@example.com", "role_code": "employee"},
            headers=sup_ctx,
        ).status_code
        == 403
    )
