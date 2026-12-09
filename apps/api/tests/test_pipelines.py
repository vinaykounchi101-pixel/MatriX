"""Automated tests for Slice 3 configurable CRM Pipelines and Stages."""

from fastapi.testclient import TestClient

from backend.modules.audit.adapters.models import AuditEventModel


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
        json={"name": name, "industry_key": "consulting"},
        headers=auth_headers,
    )
    assert res.status_code == 201
    return res.json()["id"]


def test_default_pipeline_and_stage_lifecycle_configuration_safeguards(
    client: TestClient, db_session_manager
) -> None:
    owner_h = _register_and_login(client, "pipe-owner@example.com", "Pipeline Owner")
    other_h = _register_and_login(client, "pipe-other@example.com", "Other Owner")
    mgr_h = _register_and_login(client, "pipe-mgr@example.com", "Pipeline Manager")
    sup_h = _register_and_login(client, "pipe-sup@example.com", "Pipeline Supervisor")
    aud_h = _register_and_login(client, "pipe-aud@example.com", "Pipeline Auditor")
    emp_h = _register_and_login(client, "pipe-emp@example.com", "Pipeline Employee")

    org_a = _create_org(client, owner_h, "Pipeline Org A")
    org_b = _create_org(client, other_h, "Pipeline Org B")

    owner_ctx = {**owner_h, "X-Organization-ID": org_a}
    other_ctx = {**other_h, "X-Organization-ID": org_b}
    mgr_ctx = {**mgr_h, "X-Organization-ID": org_a}
    sup_ctx = {**sup_h, "X-Organization-ID": org_a}
    aud_ctx = {**aud_h, "X-Organization-ID": org_a}
    emp_ctx = {**emp_h, "X-Organization-ID": org_a}

    for email, role_code in (
        ("pipe-mgr@example.com", "manager"),
        ("pipe-sup@example.com", "supervisor"),
        ("pipe-aud@example.com", "auditor"),
        ("pipe-emp@example.com", "employee"),
    ):
        assert (
            client.post(
                f"/api/v1/organizations/{org_a}/members",
                json={"email": email, "role_code": role_code},
                headers=owner_ctx,
            ).status_code
            == 201
        )

    # 1) Listing pipelines auto-seeds usable general-purpose default pipeline once.
    listed = client.get("/api/v1/pipelines", headers=owner_ctx)
    assert listed.status_code == 200
    assert len(listed.json()) == 1
    default_pipe = listed.json()[0]
    assert default_pipe["name"] == "Standard Pipeline"
    assert default_pipe["is_default"] is True
    assert len(default_pipe["stages"]) == 4
    assert [s["stage_category"] for s in default_pipe["stages"]] == [
        "open",
        "open",
        "won",
        "lost",
    ]
    assert default_pipe["stages"][3]["requires_lost_reason"] is True

    # 2) All read roles can list/read pipelines, but Manager/Supervisor/Auditor/Employee cannot mutate config.
    for reader_ctx in (mgr_ctx, sup_ctx, aud_ctx, emp_ctx):
        assert client.get("/api/v1/pipelines", headers=reader_ctx).status_code == 200
        assert (
            client.get(
                f"/api/v1/pipelines/{default_pipe['id']}", headers=reader_ctx
            ).status_code
            == 200
        )
        assert (
            client.post(
                "/api/v1/pipelines",
                json={"name": "Unauthorized Pipe"},
                headers=reader_ctx,
            ).status_code
            == 403
        )
        assert (
            client.patch(
                f"/api/v1/pipelines/{default_pipe['id']}",
                json={"name": "Hacked Name"},
                headers=reader_ctx,
            ).status_code
            == 403
        )
        assert (
            client.post(
                f"/api/v1/pipelines/{default_pipe['id']}/stages",
                json={"name": "Rogue Stage"},
                headers=reader_ctx,
            ).status_code
            == 403
        )

    # 3) Custom field definition for opportunity stage required_fields validation.
    assert (
        client.post(
            "/api/v1/custom-fields",
            json={
                "entity_type": "opportunity",
                "field_key": "contract_ref",
                "label": "Contract Ref",
                "field_type": "text",
            },
            headers=owner_ctx,
        ).status_code
        == 201
    )

    # Unknown stage required_field fails validation (422).
    assert (
        client.post(
            "/api/v1/pipelines",
            json={
                "name": "Bad Req Pipe",
                "stages": [
                    {"name": "Intake", "stage_category": "open", "required_fields": ["custom_fields.nonexistent"]}
                ],
            },
            headers=owner_ctx,
        ).status_code
        == 422
    )

    # Create a custom pipeline with required fields and duplicate-stage guard.
    assert (
        client.post(
            "/api/v1/pipelines",
            json={
                "name": "Duplicate Stage Pipe",
                "stages": [
                    {"name": "Discovery", "stage_category": "open"},
                    {"name": "discovery", "stage_category": "open"},
                ],
            },
            headers=owner_ctx,
        ).status_code
        == 422
    )

    custom_pipe = client.post(
        "/api/v1/pipelines",
        json={
            "name": "Enterprise Advisory",
            "description": "Custom advisory engagement track",
            "is_default": False,
            "stages": [
                {"name": "Intake", "stage_category": "open"},
                {
                    "name": "Committee Review",
                    "stage_category": "open",
                    "required_fields": ["amount", "custom_fields.contract_ref"],
                },
                {"name": "Approved", "stage_category": "won"},
                {"name": "Declined", "stage_category": "lost", "requires_lost_reason": True},
            ],
        },
        headers=owner_ctx,
    )
    assert custom_pipe.status_code == 201
    cp_data = custom_pipe.json()
    assert len(cp_data["stages"]) == 4

    # Duplicate active pipeline name (case-insensitive) fails 409.
    assert (
        client.post(
            "/api/v1/pipelines",
            json={"name": "enterprise advisory"},
            headers=owner_ctx,
        ).status_code
        == 409
    )

    # Cross-tenant pipeline isolation & org-A/org-B independent default.
    assert client.get(f"/api/v1/pipelines/{cp_data['id']}", headers=other_ctx).status_code == 404
    assert (
        client.patch(
            f"/api/v1/pipelines/{cp_data['id']}",
            json={"name": "CrossTenantTamper"},
            headers=other_ctx,
        ).status_code
        == 404
    )
    assert client.get("/api/v1/pipelines", headers=other_ctx).json()[0]["name"] == "Standard Pipeline"

    # 4) Opportunity creation in Committee Review's Intake stage, then rename/reorder stages cleanly.
    intake_id = cp_data["stages"][0]["id"]
    review_id = cp_data["stages"][1]["id"]
    approved_id = cp_data["stages"][2]["id"]
    declined_id = cp_data["stages"][3]["id"]

    opp = client.post(
        "/api/v1/opportunities",
        json={"title": "Advisory Deal", "pipeline_id": cp_data["id"], "stage_id": intake_id},
        headers=owner_ctx,
    )
    assert opp.status_code == 201
    opp_id = opp.json()["id"]

    # Renaming Intake keeps stable stage_id on existing Opportunity.
    renamed = client.patch(
        f"/api/v1/pipelines/{cp_data['id']}/stages/{intake_id}",
        json={"name": "Initial Intake"},
        headers=owner_ctx,
    )
    assert renamed.status_code == 200
    assert renamed.json()["id"] == intake_id
    assert client.get(f"/api/v1/opportunities/{opp_id}", headers=owner_ctx).json()["stage_name"] == "Initial Intake"

    # Reorder stages safely without changing stage IDs or moving Opportunity; reject mismatched stage_ids.
    assert (
        client.post(
            f"/api/v1/pipelines/{cp_data['id']}/stages/reorder",
            json={"stage_ids": [intake_id, review_id]},
            headers=owner_ctx,
        ).status_code
        == 422
    )
    reordered = client.post(
        f"/api/v1/pipelines/{cp_data['id']}/stages/reorder",
        json={"stage_ids": [review_id, intake_id, approved_id, declined_id]},
        headers=owner_ctx,
    )
    assert reordered.status_code == 200
    assert [s["id"] for s in reordered.json()] == [review_id, intake_id, approved_id, declined_id]
    assert client.get(f"/api/v1/opportunities/{opp_id}", headers=owner_ctx).json()["stage_id"] == intake_id

    # Cannot deactivate stage while an active Opportunity sits in it, nor archive pipeline with active Opportunities!
    assert (
        client.post(
            f"/api/v1/pipelines/{cp_data['id']}/stages/{intake_id}/deactivate",
            headers=owner_ctx,
        ).status_code
        == 409
    )
    assert (
        client.post(
            f"/api/v1/pipelines/{cp_data['id']}/archive",
            headers=owner_ctx,
        ).status_code
        == 409
    )
    # Cannot archive active default pipeline.
    assert (
        client.post(
            f"/api/v1/pipelines/{default_pipe['id']}/archive",
            headers=owner_ctx,
        ).status_code
        == 409
    )

    # Add stage, then deactivate unused stage & reactivate it.
    added_stage = client.post(
        f"/api/v1/pipelines/{cp_data['id']}/stages",
        json={"name": "Optional Hold", "stage_category": "open"},
        headers=owner_ctx,
    )
    assert added_stage.status_code == 201
    hold_id = added_stage.json()["id"]

    deact = client.post(
        f"/api/v1/pipelines/{cp_data['id']}/stages/{hold_id}/deactivate",
        headers=owner_ctx,
    )
    assert deact.status_code == 200
    assert deact.json()["is_active"] is False

    react = client.post(
        f"/api/v1/pipelines/{cp_data['id']}/stages/{hold_id}/reactivate",
        headers=owner_ctx,
    )
    assert react.status_code == 200
    assert react.json()["is_active"] is True

    # Set custom pipeline as default, archive opp in it? No, archive Standard Pipeline once unused & non-default!
    assert (
        client.patch(
            f"/api/v1/pipelines/{cp_data['id']}",
            json={"is_default": True},
            headers=owner_ctx,
        ).status_code
        == 200
    )
    archived_std = client.post(
        f"/api/v1/pipelines/{default_pipe['id']}/archive",
        headers=owner_ctx,
    )
    assert archived_std.status_code == 200
    assert archived_std.json()["status"] == "archived"
    assert (
        client.post(
            f"/api/v1/pipelines/{default_pipe['id']}/stages",
            json={"name": "Blocked Stage"},
            headers=owner_ctx,
        ).status_code
        == 409
    )

    # Audit events check.
    session_gen = db_session_manager.get_session()
    session = next(session_gen)
    try:
        events = {
            e.event_type
            for e in session.query(AuditEventModel)
            .filter(AuditEventModel.organization_id == org_a)
            .all()
        }
        assert {
            "crm.pipeline.created",
            "crm.pipeline.updated",
            "crm.pipeline.archived",
            "crm.stage.created",
            "crm.stage.updated",
            "crm.stage.reordered",
            "crm.stage.deactivated",
            "crm.stage.reactivated",
        }.issubset(events)
    finally:
        session_gen.close()


def test_pipeline_cookie_csrf_and_origin_validation(client: TestClient) -> None:
    assert (
        client.post(
            "/api/v1/auth/register",
            json={"email": "pcsrf@example.com", "full_name": "Cookie Pipe", "password": "StrongPass123!"},
        ).status_code
        == 201
    )
    login = client.post(
        "/api/v1/auth/login",
        json={"email": "pcsrf@example.com", "password": "StrongPass123!"},
        headers={"Origin": "http://localhost:3000"},
    )
    assert login.status_code == 200
    csrf_token = client.cookies.get("matrix_csrf_token")
    assert csrf_token

    org_id = client.post(
        "/api/v1/organizations",
        json={"name": "Pipe CSRF Org", "industry_key": "saas"},
        headers={"Origin": "http://localhost:3000", "X-CSRF-Token": csrf_token},
    ).json()["id"]

    # Missing CSRF and untrusted Origin fail 403.
    assert (
        client.post(
            "/api/v1/pipelines",
            json={"name": "Blocked Pipe"},
            headers={"Origin": "http://localhost:3000"},
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/api/v1/pipelines",
            json={"name": "Blocked Pipe"},
            headers={"Origin": "https://evil.example", "X-CSRF-Token": csrf_token},
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/api/v1/pipelines",
            json={"name": "Cookie Authorized Pipe"},
            headers={"Origin": "http://localhost:3000", "X-CSRF-Token": csrf_token},
        ).status_code
        == 201
    )
    assert org_id


def test_admin_stage_config_inactive_reordering_and_archived_safeguards(
    client: TestClient,
) -> None:
    owner_h = _register_and_login(client, "padm-owner@example.com", "Pipe Owner")
    admin_h = _register_and_login(client, "padm-admin@example.com", "Pipe Admin")
    org_id = _create_org(client, owner_h, "Pipe Admin Org")
    owner_ctx = {**owner_h, "X-Organization-ID": org_id}
    admin_ctx = {**admin_h, "X-Organization-ID": org_id}

    assert (
        client.post(
            f"/api/v1/organizations/{org_id}/members",
            json={"email": "padm-admin@example.com", "role_code": "admin"},
            headers=owner_ctx,
        ).status_code
        == 201
    )

    cf_res = client.post(
        "/api/v1/custom-fields",
        json={
            "entity_type": "opportunity",
            "field_key": "exec_sponsor",
            "label": "Executive Sponsor",
            "field_type": "text",
        },
        headers=admin_ctx,
    )
    assert cf_res.status_code == 201

    # Ensure default Standard Pipeline exists first so the custom pipeline remains non-default.
    assert client.get("/api/v1/pipelines", headers=admin_ctx).status_code == 200

    pipe = client.post(
        "/api/v1/pipelines",
        json={
            "name": "Admin Configured Track",
            "is_default": False,
            "stages": [
                {"name": "Stage 1", "stage_category": "open"},
                {"name": "Stage 2", "stage_category": "open"},
                {"name": "Stage 3", "stage_category": "won"},
            ],
        },
        headers=admin_ctx,
    )
    assert pipe.status_code == 201
    pipe_id = pipe.json()["id"]
    s1, s2, s3 = pipe.json()["stages"]

    # Reject unknown custom-field requirement on stage update, accept active custom-field key.
    assert (
        client.patch(
            f"/api/v1/pipelines/{pipe_id}/stages/{s2['id']}",
            json={"required_fields": ["custom_fields.nonexistent_key"]},
            headers=admin_ctx,
        ).status_code
        == 422
    )
    upd_stage = client.patch(
        f"/api/v1/pipelines/{pipe_id}/stages/{s2['id']}",
        json={
            "name": "Executive Review",
            "stage_category": "lost",
            "required_fields": ["amount", "custom_fields.exec_sponsor"],
            "requires_lost_reason": True,
        },
        headers=admin_ctx,
    )
    assert upd_stage.status_code == 200
    assert upd_stage.json()["stage_category"] == "lost"
    assert upd_stage.json()["requires_lost_reason"] is True
    assert upd_stage.json()["required_fields"] == ["amount", "custom_fields.exec_sponsor"]

    # Deactivate Stage 1, then reorder remaining active stages [s3, s2] cleanly.
    assert (
        client.post(
            f"/api/v1/pipelines/{pipe_id}/stages/{s1['id']}/deactivate",
            headers=admin_ctx,
        ).status_code
        == 200
    )
    reordered = client.post(
        f"/api/v1/pipelines/{pipe_id}/stages/reorder",
        json={"stage_ids": [s3["id"], s2["id"]]},
        headers=admin_ctx,
    )
    assert reordered.status_code == 200
    active_ids = [s["id"] for s in reordered.json() if s["is_active"]]
    assert active_ids == [s3["id"], s2["id"]]
    assert any(s["id"] == s1["id"] and not s["is_active"] for s in reordered.json())

    # Archive unused pipeline -> reject subsequent pipeline rename, reorder, and stage reactivation.
    assert (
        client.post(f"/api/v1/pipelines/{pipe_id}/archive", headers=admin_ctx).status_code
        == 200
    )
    assert (
        client.patch(
            f"/api/v1/pipelines/{pipe_id}", json={"name": "Cannot Rename"}, headers=admin_ctx
        ).status_code
        == 409
    )
    assert (
        client.post(
            f"/api/v1/pipelines/{pipe_id}/stages/{s1['id']}/reactivate",
            headers=admin_ctx,
        ).status_code
        == 409
    )
    assert (
        client.post(
            f"/api/v1/pipelines/{pipe_id}/stages/reorder",
            json={"stage_ids": [s3["id"], s2["id"]]},
            headers=admin_ctx,
        ).status_code
        == 409
    )
