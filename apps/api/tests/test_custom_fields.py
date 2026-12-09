"""Automated tests for the reusable CRM custom-field engine (Slice 1)."""

from fastapi.testclient import TestClient
import pytest
from sqlalchemy.exc import IntegrityError

from backend.modules.audit.adapters.models import AuditEventModel
from backend.modules.crm.adapters.custom_field_repository import (
    SqlAlchemyCustomFieldRepository,
)
from backend.modules.crm.adapters.models import CustomFieldValueModel
from backend.modules.crm.application.custom_field_service import CustomFieldService
from backend.platform.context import TenantContext
from backend.platform.errors import ValidationError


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
        json={"name": name, "industry_key": "education"},
        headers=auth_headers,
    )
    assert res.status_code == 201
    return res.json()["id"]


def test_custom_field_all_12_types_validation_and_archive_preservation(
    client: TestClient, db_session_manager
) -> None:
    owner_h = _register_and_login(client, "cf-owner@example.com", "CF Owner")
    emp_h = _register_and_login(client, "cf-emp@example.com", "CF Employee")
    org_id = _create_org(client, owner_h, "EduScale")

    owner_ctx = {**owner_h, "X-Organization-ID": org_id}
    emp_ctx = {**emp_h, "X-Organization-ID": org_id}

    assert (
        client.post(
            f"/api/v1/organizations/{org_id}/members",
            json={"email": "cf-emp@example.com", "role_code": "employee"},
            headers=owner_ctx,
        ).status_code
        == 201
    )

    # RBAC: employee cannot create custom field definitions.
    assert (
        client.post(
            "/api/v1/custom-fields",
            json={
                "entity_type": "account",
                "field_key": "campus_code",
                "label": "Campus Code",
                "field_type": "text",
            },
            headers=emp_ctx,
        ).status_code
        == 403
    )

    # Definitions supported for lead, account, contact, opportunity.
    for entity in ("lead", "opportunity"):
        res = client.post(
            "/api/v1/custom-fields",
            json={
                "entity_type": entity,
                "field_key": f"{entity}_tag",
                "label": f"{entity.title()} Tag",
                "field_type": "text",
            },
            headers=owner_ctx,
        )
        assert res.status_code == 201

    # Create all 12 field types on Account (including 1 required field).
    account_defs = [
        {"entity_type": "account", "field_key": "program_code", "label": "Program Code", "field_type": "text", "is_required": True},
        {"entity_type": "account", "field_key": "notes_long", "label": "Notes", "field_type": "long_text"},
        {"entity_type": "account", "field_key": "student_seats", "label": "Seats", "field_type": "integer"},
        {"entity_type": "account", "field_key": "discount_pct", "label": "Discount %", "field_type": "decimal"},
        {"entity_type": "account", "field_key": "is_accredited", "label": "Accredited", "field_type": "boolean"},
        {"entity_type": "account", "field_key": "renewal_date", "label": "Renewal Date", "field_type": "date"},
        {
            "entity_type": "account",
            "field_key": "tier",
            "label": "Tier",
            "field_type": "single_select",
            "options": ["standard", "enterprise"],
        },
        {
            "entity_type": "account",
            "field_key": "channels",
            "label": "Channels",
            "field_type": "multi_select",
            "options": ["web", "phone", "in_person"],
        },
        {"entity_type": "account", "field_key": "portal_url", "label": "Portal URL", "field_type": "url"},
        {"entity_type": "account", "field_key": "billing_email", "label": "Billing Email", "field_type": "email"},
        {"entity_type": "account", "field_key": "support_phone", "label": "Support Phone", "field_type": "phone"},
        {"entity_type": "account", "field_key": "annual_budget", "label": "Annual Budget", "field_type": "currency"},
    ]
    def_ids: dict[str, str] = {}
    for payload in account_defs:
        res = client.post("/api/v1/custom-fields", json=payload, headers=owner_ctx)
        assert res.status_code == 201, res.text
        def_ids[payload["field_key"]] = res.json()["id"]

    # Create a Contact definition to verify entity-compatibility enforcement.
    c_def = client.post(
        "/api/v1/custom-fields",
        json={
            "entity_type": "contact",
            "field_key": "preferred_language",
            "label": "Preferred Language",
            "field_type": "single_select",
            "options": ["en", "es", "hi"],
        },
        headers=owner_ctx,
    )
    assert c_def.status_code == 201

    # Employee can list custom field definitions.
    assert len(client.get("/api/v1/custom-fields?entity_type=account", headers=emp_ctx).json()) == 12

    # Missing required custom field rejected.
    missing_req = client.post(
        "/api/v1/accounts",
        json={"name": "Oakridge Academy", "custom_fields": {"student_seats": 100}},
        headers=emp_ctx,
    )
    assert missing_req.status_code == 422

    # Invalid custom-field type / option / entity mismatch / format validations.
    invalid_payloads = [
        {"program_code": "EDU-1", "student_seats": True},  # bool is not int
        {"program_code": "EDU-1", "is_accredited": "yes"},  # string is not boolean
        {"program_code": "EDU-1", "renewal_date": "15-01-2026"},  # bad ISO date
        {"program_code": "EDU-1", "tier": "platinum"},  # invalid single_select option
        {"program_code": "EDU-1", "channels": ["web", "sms"]},  # invalid multi_select option
        {"program_code": "EDU-1", "portal_url": "javascript:alert(1)"},  # unsafe URL scheme
        {"program_code": "EDU-1", "billing_email": "not-an-email"},  # invalid email
        {"program_code": "EDU-1", "support_phone": "abc"},  # invalid phone
        {"program_code": "EDU-1", "annual_budget": {"amount": "10.12345", "currency": "USD"}},  # >4 decimals
        {"program_code": "EDU-1", "preferred_language": "en"},  # contact field on account
        {"program_code": "EDU-1", "nonexistent_field": "x"},  # unknown field
    ]
    for bad_cf in invalid_payloads:
        res = client.post(
            "/api/v1/accounts",
            json={"name": "Bad CF Co", "custom_fields": bad_cf},
            headers=emp_ctx,
        )
        assert res.status_code == 422, f"Expected 422 for {bad_cf}, got {res.status_code}"

    # Valid Account creation with all 12 typed values.
    valid_acc = client.post(
        "/api/v1/accounts",
        json={
            "name": "Oakridge Academy",
            "custom_fields": {
                "program_code": "EDU-2026",
                "notes_long": "Multi-campus rollout",
                "student_seats": 450,
                "discount_pct": "12.50",
                "is_accredited": True,
                "renewal_date": "2027-06-30",
                "tier": "enterprise",
                "channels": ["web", "in_person"],
                "portal_url": "https://portal.oakridge.edu",
                "billing_email": "Billing@Oakridge.EDU",
                "support_phone": "+1-555-200-4400",
                "annual_budget": {"amount": "125000.75", "currency": "usd"},
            },
        },
        headers=emp_ctx,
    )
    assert valid_acc.status_code == 201, valid_acc.text
    acc_data = valid_acc.json()
    assert acc_data["custom_fields"]["annual_budget"] == {
        "amount": "125000.7500",
        "currency": "USD",
    }
    assert acc_data["custom_fields"]["discount_pct"] == "12.5000"
    assert acc_data["custom_fields"]["billing_email"] == "billing@oakridge.edu"
    assert acc_data["custom_fields"]["channels"] == ["web", "in_person"]

    # Clearing required custom field on update rejected.
    clear_req = client.patch(
        f"/api/v1/accounts/{acc_data['id']}",
        json={"custom_fields": {"program_code": None}},
        headers=emp_ctx,
    )
    assert clear_req.status_code == 422

    # Archive 'tier' definition: historical value MUST remain readable, new writes rejected!
    arch_def = client.post(
        f"/api/v1/custom-fields/{def_ids['tier']}/archive",
        headers=owner_ctx,
    )
    assert arch_def.status_code == 200
    assert arch_def.json()["status"] == "archived"

    # Existing record still returns historical 'tier' value.
    fetched = client.get(f"/api/v1/accounts/{acc_data['id']}", headers=emp_ctx)
    assert fetched.status_code == 200
    assert fetched.json()["custom_fields"]["tier"] == "enterprise"

    # Assigning archived field on a new or updated record is rejected.
    assign_archived = client.patch(
        f"/api/v1/accounts/{acc_data['id']}",
        json={"custom_fields": {"tier": "standard"}},
        headers=emp_ctx,
    )
    assert assign_archived.status_code == 422

    # Updating another field on existing record succeeds cleanly without touching archived 'tier'.
    upd_ok = client.patch(
        f"/api/v1/accounts/{acc_data['id']}",
        json={"custom_fields": {"student_seats": 500}},
        headers=emp_ctx,
    )
    assert upd_ok.status_code == 200
    assert upd_ok.json()["custom_fields"]["student_seats"] == 500
    assert upd_ok.json()["custom_fields"]["tier"] == "enterprise"

    # Audit events check.
    session_gen = db_session_manager.get_session()
    session = next(session_gen)
    try:
        events = {
            e.event_type
            for e in session.query(AuditEventModel)
            .filter(AuditEventModel.organization_id == org_id)
            .all()
        }
        assert {"crm.custom_field.created", "crm.custom_field.archived"}.issubset(events)
    finally:
        session_gen.close()


def test_custom_field_cross_tenant_and_db_target_integrity(
    client: TestClient, db_session_manager
) -> None:
    a_h = _register_and_login(client, "cf-a@example.com", "CF Tenant A")
    b_h = _register_and_login(client, "cf-b@example.com", "CF Tenant B")
    org_a = _create_org(client, a_h, "CF Alpha")
    org_b = _create_org(client, b_h, "CF Beta")

    a_ctx = {**a_h, "X-Organization-ID": org_a}
    b_ctx = {**b_h, "X-Organization-ID": org_b}

    def_a = client.post(
        "/api/v1/custom-fields",
        json={
            "entity_type": "account",
            "field_key": "alpha_only",
            "label": "Alpha Only",
            "field_type": "text",
        },
        headers=a_ctx,
    ).json()

    acc_a = client.post(
        "/api/v1/accounts",
        json={"name": "Alpha Co"},
        headers=a_ctx,
    ).json()
    contact_a = client.post(
        "/api/v1/contacts",
        json={"first_name": "Alex"},
        headers=a_ctx,
    ).json()

    # Tenant B cannot read/update/archive Tenant A's definition or assign Tenant A's key.
    assert client.get(f"/api/v1/custom-fields/{def_a['id']}", headers=b_ctx).status_code == 404
    assert (
        client.post(
            f"/api/v1/custom-fields/{def_a['id']}/archive",
            headers=b_ctx,
        ).status_code
        == 404
    )
    assert (
        client.post(
            "/api/v1/accounts",
            json={"name": "Beta Co", "custom_fields": {"alpha_only": "leak"}},
            headers=b_ctx,
        ).status_code
        == 422
    )

    # Direct DB integrity checks:
    # 1) CheckConstraint forbids entity_type='account' with contact_id populated.
    # 2) Composite FK forbids attaching an 'account' definition to a contact_id.
    session_gen = db_session_manager.get_session()
    session = next(session_gen)
    try:
        bad_check = CustomFieldValueModel(
            organization_id=org_a,
            field_definition_id=def_a["id"],
            entity_type="account",
            account_id=acc_a["id"],
            contact_id=contact_a["id"],
            value_text="invalid-both-targets",
        )
        session.add(bad_check)
        with pytest.raises(IntegrityError):
            session.flush()
        session.rollback()

        bad_fk_entity = CustomFieldValueModel(
            organization_id=org_a,
            field_definition_id=def_a["id"],
            entity_type="contact",
            account_id=None,
            contact_id=contact_a["id"],
            value_text="wrong-entity-def",
        )
        session.add(bad_fk_entity)
        with pytest.raises(IntegrityError):
            session.flush()
        session.rollback()
    finally:
        session_gen.close()


def test_contact_custom_fields_definition_patch_and_unsupported_value_targets(
    client: TestClient, db_session_manager
) -> None:
    owner_h = _register_and_login(client, "cf-contact-owner@example.com", "CF Owner")
    org_id = _create_org(client, owner_h, "Contact CF Org")
    ctx_headers = {**owner_h, "X-Organization-ID": org_id}

    # Create Contact custom-field definitions (required text, select, currency, date).
    req_def = client.post(
        "/api/v1/custom-fields",
        json={
            "entity_type": "contact",
            "field_key": "badge_code",
            "label": "Badge Code",
            "field_type": "text",
            "is_required": True,
        },
        headers=ctx_headers,
    )
    assert req_def.status_code == 201
    req_def_id = req_def.json()["id"]

    select_def = client.post(
        "/api/v1/custom-fields",
        json={
            "entity_type": "contact",
            "field_key": "contact_tier",
            "label": "Contact Tier",
            "field_type": "single_select",
            "is_required": False,
            "options": ["silver", "gold"],
        },
        headers=ctx_headers,
    )
    assert select_def.status_code == 201
    select_def_id = select_def.json()["id"]

    currency_def = client.post(
        "/api/v1/custom-fields",
        json={
            "entity_type": "contact",
            "field_key": "retainer_fee",
            "label": "Retainer Fee",
            "field_type": "currency",
        },
        headers=ctx_headers,
    )
    assert currency_def.status_code == 201

    # PATCH definition: update label, options, and toggle is_required cleanly.
    patched_select = client.patch(
        f"/api/v1/custom-fields/{select_def_id}",
        json={
            "label": "VIP Tier",
            "is_required": True,
            "options": ["silver", "gold", "platinum"],
        },
        headers=ctx_headers,
    )
    assert patched_select.status_code == 200
    assert patched_select.json()["label"] == "VIP Tier"
    assert patched_select.json()["is_required"] is True
    assert patched_select.json()["options"] == ["silver", "gold", "platinum"]

    # Reject setting options on a non-select definition, and empty select options.
    assert (
        client.patch(
            f"/api/v1/custom-fields/{req_def_id}",
            json={"options": ["a"]},
            headers=ctx_headers,
        ).status_code
        == 422
    )
    assert (
        client.patch(
            f"/api/v1/custom-fields/{select_def_id}",
            json={"options": []},
            headers=ctx_headers,
        ).status_code
        == 422
    )

    # Contact creation fails if required custom fields are missing.
    assert (
        client.post(
            "/api/v1/contacts",
            json={"first_name": "Nora", "custom_fields": {"badge_code": "B-1"}},
            headers=ctx_headers,
        ).status_code
        == 422
    )

    # Contact creation & read persist typed custom fields end-to-end.
    created_contact = client.post(
        "/api/v1/contacts",
        json={
            "first_name": "Nora",
            "last_name": "Vance",
            "custom_fields": {
                "badge_code": "B-100",
                "contact_tier": "platinum",
                "retainer_fee": {"amount": "2400.50", "currency": "eur"},
            },
        },
        headers=ctx_headers,
    )
    assert created_contact.status_code == 201
    contact_id = created_contact.json()["id"]
    assert created_contact.json()["custom_fields"] == {
        "badge_code": "B-100",
        "contact_tier": "platinum",
        "retainer_fee": {"amount": "2400.5000", "currency": "EUR"},
    }

    fetched_contact = client.get(f"/api/v1/contacts/{contact_id}", headers=ctx_headers)
    assert fetched_contact.status_code == 200
    assert fetched_contact.json()["custom_fields"]["contact_tier"] == "platinum"

    listed_contacts = client.get("/api/v1/contacts", headers=ctx_headers)
    assert listed_contacts.status_code == 200
    assert listed_contacts.json()["items"][0]["custom_fields"]["badge_code"] == "B-100"

    # Update Contact custom field.
    updated_contact = client.patch(
        f"/api/v1/contacts/{contact_id}",
        json={"custom_fields": {"contact_tier": "gold"}},
        headers=ctx_headers,
    )
    assert updated_contact.status_code == 200
    assert updated_contact.json()["custom_fields"]["contact_tier"] == "gold"

    # Archive Contact custom field definition: PATCH on archived definition fails (409),
    # writing archived field on Contact fails (422), and historical value remains readable.
    assert (
        client.post(
            f"/api/v1/custom-fields/{select_def_id}/archive", headers=ctx_headers
        ).status_code
        == 200
    )
    assert (
        client.patch(
            f"/api/v1/custom-fields/{select_def_id}",
            json={"label": "Blocked Edit"},
            headers=ctx_headers,
        ).status_code
        == 409
    )
    assert (
        client.patch(
            f"/api/v1/contacts/{contact_id}",
            json={"custom_fields": {"contact_tier": "silver"}},
            headers=ctx_headers,
        ).status_code
        == 422
    )
    assert (
        client.get(f"/api/v1/contacts/{contact_id}", headers=ctx_headers).json()[
            "custom_fields"
        ]["contact_tier"]
        == "gold"
    )

    # Audit check for crm.custom_field.updated.
    session_gen = db_session_manager.get_session()
    session = next(session_gen)
    try:
        events = {
            e.event_type
            for e in session.query(AuditEventModel)
            .filter(AuditEventModel.organization_id == org_id)
            .all()
        }
        assert "crm.custom_field.updated" in events

        # Opportunity is now supported in Slice 3; verify truly unsupported target fails clearly.
        tenant_ctx = TenantContext(
            organization_id=org_id,
            membership_id="m-1",
            role_code="owner",
            permissions=frozenset(),
        )
        cf_service = CustomFieldService(session)
        cf_repo = SqlAlchemyCustomFieldRepository(session)
        for unsupported in ("task",):
            with pytest.raises(ValidationError, match="Unsupported custom-field entity_type"):
                cf_service.apply_values_in_transaction(
                    tenant_ctx,
                    entity_type=unsupported,
                    record_id="00000000-0000-0000-0000-000000000001",
                    custom_fields_payload={},
                    is_create=True,
                )
            with pytest.raises(ValidationError, match="Unsupported custom-field entity_type"):
                cf_service.load_values_map(
                    tenant_ctx,
                    entity_type=unsupported,
                    record_id="00000000-0000-0000-0000-000000000001",
                )
            with pytest.raises(ValidationError, match="Unsupported custom-field entity_type"):
                cf_service.load_values_map_bulk(
                    tenant_ctx,
                    entity_type=unsupported,
                    record_ids=["00000000-0000-0000-0000-000000000001"],
                )
            with pytest.raises(ValidationError, match="account, contact, lead, opportunity"):
                cf_repo.list_values_for_record(
                    tenant_ctx,
                    entity_type=unsupported,
                    record_id="00000000-0000-0000-0000-000000000001",
                )
    finally:
        session_gen.close()
