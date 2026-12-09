"""Automated tests for Slice 3 Opportunities, stage transitions, relationships, RBAC, and custom fields."""

from fastapi.testclient import TestClient
import pytest
from sqlalchemy.exc import IntegrityError

from backend.modules.audit.adapters.models import AuditEventModel
from backend.modules.crm.adapters.models import (
    CustomFieldValueModel,
    OpportunityModel,
)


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
        json={"name": name, "industry_key": "logistics"},
        headers=auth_headers,
    )
    assert res.status_code == 201
    return res.json()["id"]


def test_opportunity_crud_stage_transitions_custom_fields_and_relationships(
    client: TestClient, db_session_manager
) -> None:
    owner_h = _register_and_login(client, "opp-owner@example.com", "Opp Owner")
    other_h = _register_and_login(client, "opp-other@example.com", "Other Tenant")
    org_a = _create_org(client, owner_h, "Opp Tenant A")
    org_b = _create_org(client, other_h, "Opp Tenant B")

    owner_ctx = {**owner_h, "X-Organization-ID": org_a}
    other_ctx = {**other_h, "X-Organization-ID": org_b}

    # Create Account, Contact, and Lead in Org A + Org B entities for cross-tenant tests.
    acc_a = client.post("/api/v1/accounts", json={"name": "Global Freight"}, headers=owner_ctx).json()
    con_a = client.post(
        "/api/v1/contacts",
        json={"first_name": "Elena", "last_name": "Rostova", "email": "elena@freight.test"},
        headers=owner_ctx,
    ).json()
    lead_a = client.post(
        "/api/v1/leads",
        json={"first_name": "Inbound", "last_name": "Prospect", "source": "web"},
        headers=owner_ctx,
    ).json()

    acc_b = client.post("/api/v1/accounts", json={"name": "Foreign Freight"}, headers=other_ctx).json()
    pipe_b = client.get("/api/v1/pipelines", headers=other_ctx).json()[0]

    # Create all 12 custom-field types on 'opportunity' (including required text + select + currency + required stage field).
    opp_defs = [
        {"entity_type": "opportunity", "field_key": "deal_code", "label": "Deal Code", "field_type": "text", "is_required": True},
        {"entity_type": "opportunity", "field_key": "scope_summary", "label": "Scope Summary", "field_type": "long_text"},
        {"entity_type": "opportunity", "field_key": "unit_count", "label": "Units", "field_type": "integer"},
        {"entity_type": "opportunity", "field_key": "margin_pct", "label": "Margin %", "field_type": "decimal"},
        {"entity_type": "opportunity", "field_key": "is_multi_year", "label": "Multi-Year", "field_type": "boolean"},
        {"entity_type": "opportunity", "field_key": "kickoff_date", "label": "Kickoff", "field_type": "date"},
        {"entity_type": "opportunity", "field_key": "priority_tier", "label": "Priority", "field_type": "single_select", "options": ["low", "high"]},
        {"entity_type": "opportunity", "field_key": "regions", "label": "Regions", "field_type": "multi_select", "options": ["na", "eu", "apac"]},
        {"entity_type": "opportunity", "field_key": "rfp_url", "label": "RFP URL", "field_type": "url"},
        {"entity_type": "opportunity", "field_key": "buyer_email", "label": "Buyer Email", "field_type": "email"},
        {"entity_type": "opportunity", "field_key": "buyer_phone", "label": "Buyer Phone", "field_type": "phone"},
        {"entity_type": "opportunity", "field_key": "setup_fee", "label": "Setup Fee", "field_type": "currency"},
    ]
    cf_ids: dict[str, str] = {}
    for payload in opp_defs:
        r = client.post("/api/v1/custom-fields", json=payload, headers=owner_ctx)
        assert r.status_code == 201
        cf_ids[payload["field_key"]] = r.json()["id"]

    # Create custom pipeline requiring amount & scope_summary before moving to Review; Lost requires lost_reason.
    pipe_a = client.post(
        "/api/v1/pipelines",
        json={
            "name": "Logistics Engagements",
            "is_default": True,
            "stages": [
                {"name": "Intake", "stage_category": "open"},
                {
                    "name": "Commercial Review",
                    "stage_category": "open",
                    "required_fields": ["amount", "expected_close_date", "custom_fields.scope_summary"],
                },
                {"name": "Won", "stage_category": "won"},
                {"name": "Lost", "stage_category": "lost", "requires_lost_reason": True},
                {"name": "Inactive Holding", "stage_category": "open"},
            ],
        },
        headers=owner_ctx,
    ).json()
    s_intake, s_review, s_won, s_lost, s_inactive = pipe_a["stages"]
    assert (
        client.post(
            f"/api/v1/pipelines/{pipe_a['id']}/stages/{s_inactive['id']}/deactivate",
            headers=owner_ctx,
        ).status_code
        == 200
    )

    # Missing required custom field ('deal_code') fails 422; cross-tenant account/pipeline/stage fails 422.
    assert (
        client.post(
            "/api/v1/opportunities",
            json={"title": "Missing CF", "custom_fields": {}},
            headers=owner_ctx,
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/api/v1/opportunities",
            json={
                "title": "Cross Account",
                "account_id": acc_b["id"],
                "custom_fields": {"deal_code": "OPP-X"},
            },
            headers=owner_ctx,
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/api/v1/opportunities",
            json={
                "title": "Other Pipeline Stage",
                "pipeline_id": pipe_a["id"],
                "stage_id": pipe_b["stages"][0]["id"],
                "custom_fields": {"deal_code": "OPP-X"},
            },
            headers=owner_ctx,
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/api/v1/opportunities",
            json={
                "title": "Inactive Stage Create",
                "pipeline_id": pipe_a["id"],
                "stage_id": s_inactive["id"],
                "custom_fields": {"deal_code": "OPP-X"},
            },
            headers=owner_ctx,
        ).status_code
        == 422
    )

    # Create valid Opportunity linked optionally to Account, Contact, and Lead (WITHOUT converting Lead!).
    created = client.post(
        "/api/v1/opportunities",
        json={
            "title": "Q4 Fleet Expansion",
            "description": "Multi-hub rollout",
            "amount": "45000.25",
            "currency_code": "usd",
            "account_id": acc_a["id"],
            "contact_id": con_a["id"],
            "lead_id": lead_a["id"],
            "custom_fields": {
                "deal_code": "OPP-2026-01",
                "unit_count": 120,
                "margin_pct": "18.50",
                "is_multi_year": True,
                "kickoff_date": "2027-02-01",
                "priority_tier": "high",
                "regions": ["na", "eu"],
                "rfp_url": "https://rfp.freight.test/q4",
                "buyer_email": "Procurement@Freight.test",
                "buyer_phone": "+1-555-300-4400",
                "setup_fee": {"amount": "1500.00", "currency": "usd"},
            },
        },
        headers=owner_ctx,
    )
    assert created.status_code == 201, created.text
    opp = created.json()
    opp_id = opp["id"]
    assert opp["pipeline_id"] == pipe_a["id"]
    assert opp["stage_id"] == s_intake["id"]
    assert opp["amount"] == "45000.2500"
    assert opp["currency_code"] == "USD"
    assert opp["lead_id"] == lead_a["id"]
    assert opp["custom_fields"]["buyer_email"] == "procurement@freight.test"

    # Lead remains untouched & non-converted!
    lead_after = client.get(f"/api/v1/leads/{lead_a['id']}", headers=owner_ctx).json()
    assert lead_after["lead_status"] == "new"
    assert lead_after["status"] == "active"

    # Reject negative/bad precision amount and unknown select option.
    assert (
        client.patch(
            f"/api/v1/opportunities/{opp_id}",
            json={"amount": "-10.00"},
            headers=owner_ctx,
        ).status_code
        == 422
    )
    assert (
        client.patch(
            f"/api/v1/opportunities/{opp_id}",
            json={"custom_fields": {"priority_tier": "invalid_opt"}},
            headers=owner_ctx,
        ).status_code
        == 422
    )

    # Transition to Commercial Review WITHOUT required expected_close_date or scope_summary fails atomically!
    failed_transition = client.post(
        f"/api/v1/opportunities/{opp_id}/transition",
        json={
            "stage_id": s_review["id"],
            "amount": "99999.00",  # must NOT persist on failure!
            "custom_fields": {"unit_count": 999},  # must NOT persist on failure!
        },
        headers=owner_ctx,
    )
    assert failed_transition.status_code == 422
    after_fail = client.get(f"/api/v1/opportunities/{opp_id}", headers=owner_ctx).json()
    assert after_fail["stage_id"] == s_intake["id"]
    assert after_fail["amount"] == "45000.2500"
    assert after_fail["custom_fields"]["unit_count"] == 120

    # Transition to inactive stage or cross-pipeline stage fails cleanly.
    assert (
        client.post(
            f"/api/v1/opportunities/{opp_id}/transition",
            json={"stage_id": s_inactive["id"]},
            headers=owner_ctx,
        ).status_code
        == 422
    )
    assert (
        client.post(
            f"/api/v1/opportunities/{opp_id}/transition",
            json={"stage_id": pipe_b["stages"][0]["id"]},
            headers=owner_ctx,
        ).status_code
        == 422
    )

    # Valid transition providing required fields succeeds atomically.
    ok_review = client.post(
        f"/api/v1/opportunities/{opp_id}/transition",
        json={
            "stage_id": s_review["id"],
            "expected_close_date": "2027-03-15",
            "custom_fields": {"scope_summary": "Regional freight hubs"},
        },
        headers=owner_ctx,
    )
    assert ok_review.status_code == 200
    assert ok_review.json()["stage_id"] == s_review["id"]
    assert ok_review.json()["stage_name"] == "Commercial Review"

    # Transition to Lost WITHOUT lost_reason fails 422; WITH lost_reason succeeds and sets closed_at.
    assert (
        client.post(
            f"/api/v1/opportunities/{opp_id}/transition",
            json={"stage_id": s_lost["id"]},
            headers=owner_ctx,
        ).status_code
        == 422
    )
    ok_lost = client.post(
        f"/api/v1/opportunities/{opp_id}/transition",
        json={"stage_id": s_lost["id"], "lost_reason": "Budget deferred to next fiscal year"},
        headers=owner_ctx,
    )
    assert ok_lost.status_code == 200
    assert ok_lost.json()["lost_reason"] == "Budget deferred to next fiscal year"
    assert ok_lost.json()["closed_at"] is not None

    # Reopen to Won clears/updates closed_at cleanly.
    ok_won = client.post(
        f"/api/v1/opportunities/{opp_id}/transition",
        json={"stage_id": s_won["id"]},
        headers=owner_ctx,
    )
    assert ok_won.status_code == 200
    assert ok_won.json()["stage_category"] == "won"
    assert ok_won.json()["closed_at"] is not None

    # Rename stage AFTER transitions and verify historical transition names remain preserved in history!
    assert (
        client.patch(
            f"/api/v1/pipelines/{pipe_a['id']}/stages/{s_review['id']}",
            json={"name": "Exec Pricing Review"},
            headers=owner_ctx,
        ).status_code
        == 200
    )
    history = client.get(f"/api/v1/opportunities/{opp_id}/history", headers=owner_ctx)
    assert history.status_code == 200
    stage_events = [e for e in history.json() if e["event_type"] == "crm.opportunity.stage_changed"]
    assert len(stage_events) == 3
    assert [e["metadata"]["new_stage_name"] for e in stage_events] == [
        "Won",
        "Lost",
        "Commercial Review",
    ]
    assert stage_events[1]["metadata"]["lost_reason"] == "Budget deferred to next fiscal year"

    # Archive custom field definition: historical value readable, new writes rejected; archive Opportunity preserves history.
    assert client.post(f"/api/v1/custom-fields/{cf_ids['priority_tier']}/archive", headers=owner_ctx).status_code == 200
    assert (
        client.patch(
            f"/api/v1/opportunities/{opp_id}",
            json={"custom_fields": {"priority_tier": "low"}},
            headers=owner_ctx,
        ).status_code
        == 422
    )
    archived_opp = client.post(f"/api/v1/opportunities/{opp_id}/archive", headers=owner_ctx)
    assert archived_opp.status_code == 200
    assert archived_opp.json()["status"] == "archived"
    assert archived_opp.json()["custom_fields"]["priority_tier"] == "high"
    assert (
        client.post(
            f"/api/v1/opportunities/{opp_id}/transition",
            json={"stage_id": s_intake["id"]},
            headers=owner_ctx,
        ).status_code
        == 409
    )

    # DB integrity checks: composite FK forbids mismatching stage/pipeline, and cfv enforces one target!
    session_gen = db_session_manager.get_session()
    session = next(session_gen)
    try:
        bad_opp = OpportunityModel(
            organization_id=org_a,
            title="Invalid Stage Pipeline Combo",
            pipeline_id=pipe_a["id"],
            stage_id=pipe_b["stages"][0]["id"],
        )
        session.add(bad_opp)
        with pytest.raises(IntegrityError):
            session.flush()
        session.rollback()

        bad_cfv = CustomFieldValueModel(
            organization_id=org_a,
            field_definition_id=cf_ids["deal_code"],
            entity_type="opportunity",
            account_id=acc_a["id"],
            opportunity_id=opp_id,
            value_text="bad-dual-target",
        )
        session.add(bad_cfv)
        with pytest.raises(IntegrityError):
            session.flush()
        session.rollback()
    finally:
        session_gen.close()


def test_opportunity_rbac_team_scope_supervisor_auditor_and_csrf(
    client: TestClient, db_session_manager
) -> None:
    owner_h = _register_and_login(client, "orbac-owner@example.com", "Owner")
    mgr_h = _register_and_login(client, "orbac-mgr@example.com", "Manager")
    sup_h = _register_and_login(client, "orbac-sup@example.com", "Supervisor")
    aud_h = _register_and_login(client, "orbac-aud@example.com", "Auditor")
    emp1_h = _register_and_login(client, "orbac-emp1@example.com", "Emp 1")
    emp2_h = _register_and_login(client, "orbac-emp2@example.com", "Emp 2")
    other_h = _register_and_login(client, "orbac-other@example.com", "Other Tenant")

    org_a = _create_org(client, owner_h, "Opp RBAC Org A")
    org_b = _create_org(client, other_h, "Opp RBAC Org B")

    owner_ctx = {**owner_h, "X-Organization-ID": org_a}
    mgr_ctx = {**mgr_h, "X-Organization-ID": org_a}
    sup_ctx = {**sup_h, "X-Organization-ID": org_a}
    aud_ctx = {**aud_h, "X-Organization-ID": org_a}
    emp1_ctx = {**emp1_h, "X-Organization-ID": org_a}
    emp2_ctx = {**emp2_h, "X-Organization-ID": org_a}
    other_ctx = {**other_h, "X-Organization-ID": org_a}

    def _add(email: str, role_code: str) -> str:
        res = client.post(
            f"/api/v1/organizations/{org_a}/members",
            json={"email": email, "role_code": role_code},
            headers=owner_ctx,
        )
        assert res.status_code == 201
        return res.json()["membership_id"]

    mgr_mid = _add("orbac-mgr@example.com", "manager")
    sup_mid = _add("orbac-sup@example.com", "supervisor")
    _add("orbac-aud@example.com", "auditor")
    emp1_mid = _add("orbac-emp1@example.com", "employee")
    emp2_mid = _add("orbac-emp2@example.com", "employee")

    team_a = client.post("/api/v1/teams", json={"name": "Deal Team A"}, headers=owner_ctx).json()
    team_b = client.post("/api/v1/teams", json={"name": "Deal Team B"}, headers=owner_ctx).json()
    client.post(f"/api/v1/teams/{team_a['id']}/members", json={"membership_id": mgr_mid}, headers=owner_ctx)
    client.post(f"/api/v1/teams/{team_a['id']}/members", json={"membership_id": sup_mid}, headers=owner_ctx)
    client.post(f"/api/v1/teams/{team_a['id']}/members", json={"membership_id": emp1_mid}, headers=owner_ctx)
    client.post(f"/api/v1/teams/{team_b['id']}/members", json={"membership_id": emp1_mid}, headers=owner_ctx)
    client.post(f"/api/v1/teams/{team_b['id']}/members", json={"membership_id": emp2_mid}, headers=owner_ctx)

    pipe = client.get("/api/v1/pipelines", headers=owner_ctx).json()[0]
    s_open_1, s_open_2, s_won, _ = pipe["stages"]

    opp_a = client.post(
        "/api/v1/opportunities",
        json={"title": "Team A Owned", "owner_membership_id": emp1_mid, "assigned_team_id": team_a["id"]},
        headers=owner_ctx,
    ).json()["id"]
    opp_a_queue = client.post(
        "/api/v1/opportunities",
        json={"title": "Team A Queue", "owner_membership_id": None, "assigned_team_id": team_a["id"]},
        headers=owner_ctx,
    ).json()["id"]
    opp_cross_team = client.post(
        "/api/v1/opportunities",
        json={"title": "Emp1 In Team B", "owner_membership_id": emp1_mid, "assigned_team_id": team_b["id"]},
        headers=owner_ctx,
    ).json()["id"]
    opp_b = client.post(
        "/api/v1/opportunities",
        json={"title": "Team B Owned", "owner_membership_id": emp2_mid, "assigned_team_id": team_b["id"]},
        headers=owner_ctx,
    ).json()["id"]
    opp_global_unassigned = client.post(
        "/api/v1/opportunities",
        json={"title": "Global Queue", "owner_membership_id": None, "assigned_team_id": None},
        headers=owner_ctx,
    ).json()["id"]

    # Secret Team B lead for cross-scope Lead association IDOR test.
    lead_b = client.post(
        "/api/v1/leads",
        json={"first_name": "TeamBLead", "owner_membership_id": emp2_mid, "assigned_team_id": team_b["id"]},
        headers=owner_ctx,
    ).json()["id"]

    # Manager in Team A sees ONLY Team A deals + Team A queue (NOT Team B or global unassigned).
    assert {i["id"] for i in client.get("/api/v1/opportunities", headers=mgr_ctx).json()["items"]} == {
        opp_a,
        opp_a_queue,
    }
    assert client.get(f"/api/v1/opportunities/{opp_b}", headers=mgr_ctx).status_code == 403
    assert client.get(f"/api/v1/opportunities/{opp_cross_team}", headers=mgr_ctx).status_code == 403
    assert client.get(f"/api/v1/opportunities/{opp_global_unassigned}", headers=mgr_ctx).status_code == 403
    assert (
        client.patch(
            f"/api/v1/opportunities/{opp_a}",
            json={"assigned_team_id": team_b["id"]},
            headers=mgr_ctx,
        ).status_code
        == 403
    )
    assert (
        client.patch(
            f"/api/v1/opportunities/{opp_a}",
            json={"owner_membership_id": emp2_mid},
            headers=mgr_ctx,
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/api/v1/opportunities",
            json={"title": "CrossLeadLink", "lead_id": lead_b, "assigned_team_id": team_a["id"]},
            headers=mgr_ctx,
        ).status_code
        == 403
    )

    # Employee 1 sees own Deals (including opp_cross_team owned by emp1) + unassigned queue of active teams.
    assert {i["id"] for i in client.get("/api/v1/opportunities", headers=emp1_ctx).json()["items"]} == {
        opp_a,
        opp_a_queue,
        opp_cross_team,
    }
    assert client.get(f"/api/v1/opportunities/{opp_b}", headers=emp1_ctx).status_code == 403
    assert client.post(f"/api/v1/opportunities/{opp_a}/archive", headers=emp1_ctx).status_code == 403
    assert (
        client.patch(
            f"/api/v1/opportunities/{opp_a}",
            json={"owner_membership_id": emp2_mid},
            headers=emp1_ctx,
        ).status_code
        == 403
    )

    # Supervisor sees ONLY Team A deals + Team A unassigned queue (never cross-team, Team B, or global unassigned).
    assert {i["id"] for i in client.get("/api/v1/opportunities", headers=sup_ctx).json()["items"]} == {
        opp_a,
        opp_a_queue,
    }
    assert client.get("/api/v1/opportunities?search=Team B", headers=sup_ctx).json()["items"] == []
    assert client.get(f"/api/v1/opportunities/{opp_cross_team}", headers=sup_ctx).status_code == 403
    assert client.get(f"/api/v1/opportunities/{opp_global_unassigned}", headers=sup_ctx).status_code == 403
    assert client.get(f"/api/v1/opportunities/{opp_a}/history", headers=sup_ctx).status_code == 200
    assert client.get(f"/api/v1/opportunities/{opp_b}/history", headers=sup_ctx).status_code == 403
    assert (
        client.post("/api/v1/opportunities", json={"title": "SupBlocked"}, headers=sup_ctx).status_code
        == 403
    )
    assert (
        client.patch(
            f"/api/v1/opportunities/{opp_a}", json={"title": "SupBlocked"}, headers=sup_ctx
        ).status_code
        == 403
    )
    assert (
        client.post(
            f"/api/v1/opportunities/{opp_a}/transition",
            json={"stage_id": s_open_2["id"]},
            headers=sup_ctx,
        ).status_code
        == 403
    )
    assert client.post(f"/api/v1/opportunities/{opp_a}/archive", headers=sup_ctx).status_code == 403

    # Inactive Team A & removed Supervisor membership immediately revoke Opportunity access.
    assert client.patch(f"/api/v1/teams/{team_a['id']}", json={"status": "inactive"}, headers=owner_ctx).status_code == 200
    assert client.get("/api/v1/opportunities", headers=sup_ctx).json()["items"] == []
    assert client.get(f"/api/v1/opportunities/{opp_a}", headers=sup_ctx).status_code == 403
    assert client.patch(f"/api/v1/teams/{team_a['id']}", json={"status": "active"}, headers=owner_ctx).status_code == 200
    assert client.delete(f"/api/v1/teams/{team_a['id']}/members/{sup_mid}", headers=owner_ctx).status_code == 204
    assert client.get("/api/v1/opportunities", headers=sup_ctx).json()["items"] == []

    # Auditor sees org-wide Opportunities & history, zero mutations.
    assert len(client.get("/api/v1/opportunities", headers=aud_ctx).json()["items"]) == 5
    assert client.get(f"/api/v1/opportunities/{opp_b}/history", headers=aud_ctx).status_code == 200
    assert client.post("/api/v1/opportunities", json={"title": "AudBlocked"}, headers=aud_ctx).status_code == 403
    assert (
        client.post(
            f"/api/v1/opportunities/{opp_a}/transition",
            json={"stage_id": s_won["id"]},
            headers=aud_ctx,
        ).status_code
        == 403
    )
    assert client.post(f"/api/v1/opportunities/{opp_a}/archive", headers=aud_ctx).status_code == 403

    # Cross-tenant user rejected.
    assert client.get("/api/v1/opportunities", headers=other_ctx).status_code == 403
    assert client.get(f"/api/v1/opportunities/{opp_a}", headers=other_ctx).status_code == 403
    assert org_b != org_a

    # Audit denial event recorded for IDOR attempt.
    session_gen = db_session_manager.get_session()
    session = next(session_gen)
    try:
        denied = (
            session.query(AuditEventModel)
            .filter(
                AuditEventModel.organization_id == org_a,
                AuditEventModel.event_type == "crm.opportunity.access.denied",
            )
            .all()
        )
        assert len(denied) >= 1
    finally:
        session_gen.close()

    # Cookie + CSRF + Origin enforcement on Opportunity create, transition, archive.
    cookie_owner = client.post(
        "/api/v1/auth/login",
        json={"email": "orbac-owner@example.com", "password": "StrongPass123!"},
        headers={"Origin": "http://localhost:3000"},
    )
    assert cookie_owner.status_code == 200
    csrf_token = client.cookies.get("matrix_csrf_token")
    assert csrf_token
    for path, body in (
        ("/api/v1/opportunities", {"title": "Blocked Opp"}),
        (f"/api/v1/opportunities/{opp_a}/transition", {"stage_id": s_open_2["id"]}),
        (f"/api/v1/opportunities/{opp_a}/archive", {}),
    ):
        assert (
            client.post(path, json=body, headers={"Origin": "http://localhost:3000", "X-Organization-ID": org_a}).status_code
            == 403
        )
        assert (
            client.post(
                path,
                json=body,
                headers={
                    "Origin": "https://evil.example",
                    "X-CSRF-Token": csrf_token,
                    "X-Organization-ID": org_a,
                },
            ).status_code
            == 403
        )


def test_opportunity_edge_validation_cross_pipeline_update_and_filter_isolation(
    client: TestClient,
) -> None:
    owner_h = _register_and_login(client, "oedge-owner@example.com", "Edge Owner")
    other_h = _register_and_login(client, "oedge-other@example.com", "Other Owner")
    sup_h = _register_and_login(client, "oedge-sup@example.com", "Edge Supervisor")
    emp_h = _register_and_login(client, "oedge-emp@example.com", "Edge Employee")

    org_a = _create_org(client, owner_h, "Edge Org A")
    org_b = _create_org(client, other_h, "Edge Org B")
    owner_ctx = {**owner_h, "X-Organization-ID": org_a}
    other_ctx = {**other_h, "X-Organization-ID": org_b}
    sup_ctx = {**sup_h, "X-Organization-ID": org_a}
    emp_ctx = {**emp_h, "X-Organization-ID": org_a}

    sup_mid = client.post(
        f"/api/v1/organizations/{org_a}/members",
        json={"email": "oedge-sup@example.com", "role_code": "supervisor"},
        headers=owner_ctx,
    ).json()["membership_id"]
    emp_mid = client.post(
        f"/api/v1/organizations/{org_a}/members",
        json={"email": "oedge-emp@example.com", "role_code": "employee"},
        headers=owner_ctx,
    ).json()["membership_id"]

    team_a = client.post("/api/v1/teams", json={"name": "Edge Team A"}, headers=owner_ctx).json()
    team_b = client.post("/api/v1/teams", json={"name": "Edge Team B"}, headers=owner_ctx).json()
    client.post(f"/api/v1/teams/{team_a['id']}/members", json={"membership_id": sup_mid}, headers=owner_ctx)
    client.post(f"/api/v1/teams/{team_a['id']}/members", json={"membership_id": emp_mid}, headers=owner_ctx)

    # Secondary pipeline in Org A + foreign pipeline in Org B.
    p1 = client.get("/api/v1/pipelines", headers=owner_ctx).json()[0]
    p2 = client.post(
        "/api/v1/pipelines",
        json={
            "name": "Renewal Track",
            "stages": [
                {"name": "Upcoming", "stage_category": "open"},
                {"name": "Renewed", "stage_category": "won"},
            ],
        },
        headers=owner_ctx,
    ).json()
    p_foreign = client.get("/api/v1/pipelines", headers=other_ctx).json()[0]

    # Org A archived Account/Contact/Lead + Org B Account/Contact/Lead.
    acc_arch = client.post("/api/v1/accounts", json={"name": "Archived Acc"}, headers=owner_ctx).json()
    con_arch = client.post("/api/v1/contacts", json={"first_name": "Archived", "last_name": "Con"}, headers=owner_ctx).json()
    lead_arch = client.post("/api/v1/leads", json={"first_name": "ArchivedLead"}, headers=owner_ctx).json()
    assert client.post(f"/api/v1/accounts/{acc_arch['id']}/archive", headers=owner_ctx).status_code == 200
    assert client.post(f"/api/v1/contacts/{con_arch['id']}/archive", headers=owner_ctx).status_code == 200
    assert client.post(f"/api/v1/leads/{lead_arch['id']}/archive", headers=owner_ctx).status_code == 200

    acc_a = client.post("/api/v1/accounts", json={"name": "Shared Acc"}, headers=owner_ctx).json()
    con_b = client.post("/api/v1/contacts", json={"first_name": "Foreign", "last_name": "Con"}, headers=other_ctx).json()
    lead_b = client.post("/api/v1/leads", json={"first_name": "ForeignLead"}, headers=other_ctx).json()

    # Cross-tenant pipeline & archived related entities rejected on create (422).
    assert (
        client.post(
            "/api/v1/opportunities",
            json={"title": "Foreign Pipe", "pipeline_id": p_foreign["id"]},
            headers=owner_ctx,
        ).status_code
        == 422
    )
    for bad_rel in (
        {"account_id": acc_arch["id"]},
        {"contact_id": con_arch["id"]},
        {"lead_id": lead_arch["id"]},
        {"contact_id": con_b["id"]},
        {"lead_id": lead_b["id"]},
    ):
        assert (
            client.post(
                "/api/v1/opportunities",
                json={"title": "Bad Rel", **bad_rel},
                headers=owner_ctx,
            ).status_code
            == 422
        )

    # Create employee-owned opportunity on Team A + Team B opportunity linked to same Account.
    opp_emp = client.post(
        "/api/v1/opportunities",
        json={
            "title": "Emp Deal",
            "owner_membership_id": emp_mid,
            "assigned_team_id": team_a["id"],
            "account_id": acc_a["id"],
        },
        headers=owner_ctx,
    ).json()
    opp_team_b = client.post(
        "/api/v1/opportunities",
        json={
            "title": "Team B Secret Deal",
            "assigned_team_id": team_b["id"],
            "account_id": acc_a["id"],
        },
        headers=owner_ctx,
    ).json()

    # Employee without CRM_ASSIGN cannot assign team (even their own) or clear assigned_team_id on PATCH.
    assert (
        client.post(
            "/api/v1/opportunities",
            json={"title": "Emp Assigned Self Team", "assigned_team_id": team_a["id"]},
            headers=emp_ctx,
        ).status_code
        == 403
    )
    assert (
        client.patch(
            f"/api/v1/opportunities/{opp_emp['id']}",
            json={"assigned_team_id": None},
            headers=emp_ctx,
        ).status_code
        == 403
    )

    # Supervisor filtering by shared account_id MUST ONLY see Team A's opportunity, never Team B's.
    sup_filtered = client.get(
        f"/api/v1/opportunities?account_id={acc_a['id']}", headers=sup_ctx
    )
    assert sup_filtered.status_code == 200
    assert [i["id"] for i in sup_filtered.json()["items"]] == [opp_emp["id"]]
    assert opp_team_b["id"] not in {i["id"] for i in sup_filtered.json()["items"]}

    # PATCH changing pipeline_id without stage_id or setting null pipeline_id/stage_id fails 422.
    assert (
        client.patch(
            f"/api/v1/opportunities/{opp_emp['id']}",
            json={"pipeline_id": p2["id"]},
            headers=owner_ctx,
        ).status_code
        == 422
    )
    assert (
        client.patch(
            f"/api/v1/opportunities/{opp_emp['id']}",
            json={"stage_id": None},
            headers=owner_ctx,
        ).status_code
        == 422
    )

    # PATCH changing both pipeline_id and stage_id succeeds and records stage_changed history.
    cross_pipe = client.patch(
        f"/api/v1/opportunities/{opp_emp['id']}",
        json={"pipeline_id": p2["id"], "stage_id": p2["stages"][1]["id"]},
        headers=owner_ctx,
    )
    assert cross_pipe.status_code == 200
    assert cross_pipe.json()["pipeline_id"] == p2["id"]
    assert cross_pipe.json()["stage_category"] == "won"
    assert cross_pipe.json()["closed_at"] is not None

    history = client.get(
        f"/api/v1/opportunities/{opp_emp['id']}/history", headers=owner_ctx
    ).json()
    stage_events = [e for e in history if e["event_type"] == "crm.opportunity.stage_changed"]
    assert len(stage_events) == 1
    assert stage_events[0]["metadata"]["previous_pipeline_id"] == p1["id"]
    assert stage_events[0]["metadata"]["new_pipeline_id"] == p2["id"]
