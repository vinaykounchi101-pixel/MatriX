"""Automated tests for Accounts, Contacts, Account-Contacts, and Tenant Isolation."""

from fastapi.testclient import TestClient
import pytest
from sqlalchemy.exc import IntegrityError

from backend.modules.audit.adapters.models import AuditEventModel
from backend.modules.crm.adapters.models import AccountContactModel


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
        json={"name": name, "industry_key": "healthcare"},
        headers=auth_headers,
    )
    assert res.status_code == 201
    return res.json()["id"]


def test_account_contact_crud_independent_owners_and_many_to_many(
    client: TestClient, db_session_manager
) -> None:
    owner_h = _register_and_login(client, "crm-owner@example.com", "CRM Owner")
    emp_h = _register_and_login(client, "crm-emp@example.com", "CRM Rep")
    mgr_h = _register_and_login(client, "crm-mgr@example.com", "CRM Mgr")

    org_id = _create_org(client, owner_h, "HealthFirst CRM")
    owner_ctx = {**owner_h, "X-Organization-ID": org_id}
    emp_ctx = {**emp_h, "X-Organization-ID": org_id}
    mgr_ctx = {**mgr_h, "X-Organization-ID": org_id}

    emp_membership_id = client.post(
        f"/api/v1/organizations/{org_id}/members",
        json={"email": "crm-emp@example.com", "role_code": "employee"},
        headers=owner_ctx,
    ).json()["membership_id"]
    mgr_membership_id = client.post(
        f"/api/v1/organizations/{org_id}/members",
        json={"email": "crm-mgr@example.com", "role_code": "manager"},
        headers=owner_ctx,
    ).json()["membership_id"]

    # Create two Accounts (organization & person) with independent owner = emp_membership_id.
    acc1_res = client.post(
        "/api/v1/accounts",
        json={
            "name": "Mercy Clinic",
            "account_type": "clinic_partner",
            "entity_type": "organization",
            "industry": "Healthcare",
            "website": "https://mercyclinic.example.org",
            "email": "Desk@MercyClinic.org",
            "phone": "+1-555-010-2000",
            "billing_address": {"city": "Austin", "country": "US"},
            "shipping_address": {"city": "Austin", "country": "US"},
            "owner_membership_id": emp_membership_id,
        },
        headers=emp_ctx,
    )
    assert acc1_res.status_code == 201
    acc1 = acc1_res.json()
    assert acc1["owner_membership_id"] == emp_membership_id
    assert acc1["email"] == "desk@mercyclinic.org"

    acc2_res = client.post(
        "/api/v1/accounts",
        json={
            "name": "Dr. Anita Rao Practice",
            "account_type": "individual_provider",
            "entity_type": "person",
            "owner_membership_id": mgr_membership_id,
        },
        headers=emp_ctx,
    )
    assert acc2_res.status_code == 201
    acc2 = acc2_res.json()

    # Create Contacts with independent owner = mgr_membership_id.
    c1_res = client.post(
        "/api/v1/contacts",
        json={
            "first_name": "Priya",
            "last_name": "Sharma",
            "email": "Priya.Sharma@Clinic.org",
            "phone": "+1-555-011-3000",
            "alternate_phone": "+1-555-011-3001",
            "owner_membership_id": mgr_membership_id,
        },
        headers=emp_ctx,
    )
    assert c1_res.status_code == 201
    c1 = c1_res.json()
    assert c1["display_name"] == "Priya Sharma"
    assert c1["owner_membership_id"] == mgr_membership_id
    # Account 1 owner stayed emp_membership_id independently of Contact 1 owner.
    assert client.get(f"/api/v1/accounts/{acc1['id']}", headers=emp_ctx).json()[
        "owner_membership_id"
    ] == emp_membership_id

    # Update Account owner independently.
    upd_acc = client.patch(
        f"/api/v1/accounts/{acc1['id']}",
        json={"owner_membership_id": mgr_membership_id, "industry": "Primary Care"},
        headers=emp_ctx,
    )
    assert upd_acc.status_code == 200
    assert upd_acc.json()["owner_membership_id"] == mgr_membership_id

    c2_res = client.post(
        "/api/v1/contacts",
        json={
            "first_name": "David",
            "last_name": "Kim",
            "email": "david.kim@clinic.org",
            "phone": "+1-555-011-3000",  # Same phone within same org is permitted.
        },
        headers=emp_ctx,
    )
    assert c2_res.status_code == 201
    c2 = c2_res.json()

    # Link c1 to BOTH acc1 and acc2 with different job_title / department per relationship.
    link1 = client.post(
        f"/api/v1/accounts/{acc1['id']}/contacts",
        json={
            "contact_id": c1["id"],
            "job_title": "Medical Director",
            "department": "Clinical Ops",
            "relationship_type": "executive",
            "is_primary": True,
            "start_date": "2025-01-15",
        },
        headers=emp_ctx,
    )
    assert link1.status_code == 201
    rel1_id = link1.json()["id"]
    assert link1.json()["job_title"] == "Medical Director"
    assert link1.json()["department"] == "Clinical Ops"

    link2 = client.post(
        f"/api/v1/accounts/{acc2['id']}/contacts",
        json={
            "contact_id": c1["id"],
            "job_title": "Advisory Consultant",
            "department": "Advisory",
            "relationship_type": "advisor",
            "is_primary": True,
        },
        headers=emp_ctx,
    )
    assert link2.status_code == 201

    c1_accounts = client.get(f"/api/v1/contacts/{c1['id']}/accounts", headers=emp_ctx)
    assert c1_accounts.status_code == 200
    assert len(c1_accounts.json()) == 2
    assert {r["account_id"] for r in c1_accounts.json()} == {acc1["id"], acc2["id"]}

    # Duplicate active (account, contact) link rejected.
    dup_link = client.post(
        f"/api/v1/accounts/{acc1['id']}/contacts",
        json={"contact_id": c1["id"], "job_title": "Duplicate"},
        headers=emp_ctx,
    )
    assert dup_link.status_code == 409

    # Active primary uniqueness: second active primary contact for acc1 rejected.
    second_primary = client.post(
        f"/api/v1/accounts/{acc1['id']}/contacts",
        json={
            "contact_id": c2["id"],
            "job_title": "Operations Lead",
            "is_primary": True,
        },
        headers=emp_ctx,
    )
    assert second_primary.status_code == 409

    # Link c2 as non-primary first.
    link_c2 = client.post(
        f"/api/v1/accounts/{acc1['id']}/contacts",
        json={"contact_id": c2["id"], "job_title": "Operations Lead", "is_primary": False},
        headers=emp_ctx,
    )
    assert link_c2.status_code == 201
    rel_c2_id = link_c2.json()["id"]

    # Promoting c2 while c1 is still active primary fails.
    promote_fail = client.patch(
        f"/api/v1/accounts/{acc1['id']}/contacts/{rel_c2_id}",
        json={"is_primary": True},
        headers=emp_ctx,
    )
    assert promote_fail.status_code == 409

    # End rel1, which retains history AND frees active primary slot + active pair slot.
    end_rel1 = client.post(
        f"/api/v1/accounts/{acc1['id']}/contacts/{rel1_id}/end",
        json={"end_date": "2026-01-10"},
        headers=emp_ctx,
    )
    assert end_rel1.status_code == 200
    assert end_rel1.json()["status"] == "ended"
    assert end_rel1.json()["end_date"] == "2026-01-10"

    # Now c2 can become active primary on acc1.
    promote_ok = client.patch(
        f"/api/v1/accounts/{acc1['id']}/contacts/{rel_c2_id}",
        json={"is_primary": True},
        headers=emp_ctx,
    )
    assert promote_ok.status_code == 200
    assert promote_ok.json()["is_primary"] is True

    # Re-linking c1 to acc1 after prior relationship ended succeeds and keeps ended history.
    relink = client.post(
        f"/api/v1/accounts/{acc1['id']}/contacts",
        json={
            "contact_id": c1["id"],
            "job_title": "Board Liaison",
            "department": "Governance",
            "is_primary": False,
            "start_date": "2026-02-01",
        },
        headers=emp_ctx,
    )
    assert relink.status_code == 201
    all_links = client.get(
        f"/api/v1/accounts/{acc1['id']}/contacts?include_ended=true",
        headers=emp_ctx,
    )
    assert all_links.status_code == 200
    assert len(all_links.json()) == 3
    assert [r for r in all_links.json() if r["status"] == "ended"][0]["job_title"] == "Medical Director"

    # Archival RBAC: employee cannot archive, manager can archive, history preserved!
    assert (
        client.post(f"/api/v1/accounts/{acc1['id']}/archive", headers=emp_ctx).status_code
        == 403
    )
    assert (
        client.post(f"/api/v1/contacts/{c1['id']}/archive", headers=emp_ctx).status_code
        == 403
    )

    arch_acc = client.post(f"/api/v1/accounts/{acc1['id']}/archive", headers=mgr_ctx)
    assert arch_acc.status_code == 200
    assert arch_acc.json()["status"] == "archived"

    # Relationship history remains intact after archival.
    after_arch = client.get(
        f"/api/v1/accounts/{acc1['id']}/contacts?include_ended=true",
        headers=emp_ctx,
    )
    assert after_arch.status_code == 200
    assert len(after_arch.json()) == 3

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
        assert {
            "crm.account.created",
            "crm.account.updated",
            "crm.account.archived",
            "crm.contact.created",
            "crm.account_contact.created",
            "crm.account_contact.updated",
            "crm.account_contact.ended",
        }.issubset(events)
    finally:
        session_gen.close()


def test_tenant_scoped_contact_identity_cross_tenant_denial_and_db_integrity(
    client: TestClient, db_session_manager
) -> None:
    a_h = _register_and_login(client, "crm-a@example.com", "Owner A")
    b_h = _register_and_login(client, "crm-b@example.com", "Owner B")
    org_a = _create_org(client, a_h, "Tenant Alpha")
    org_b = _create_org(client, b_h, "Tenant Beta")

    a_ctx = {**a_h, "X-Organization-ID": org_a}
    b_ctx = {**b_h, "X-Organization-ID": org_b}

    # Same email & phone allowed in TWO different tenants; duplicate email denied inside same tenant.
    c_a = client.post(
        "/api/v1/contacts",
        json={
            "first_name": "Sam",
            "last_name": "Lee",
            "email": "sam.lee@shared.example.com",
            "phone": "+1-555-999-0001",
        },
        headers=a_ctx,
    )
    assert c_a.status_code == 201

    c_b = client.post(
        "/api/v1/contacts",
        json={
            "first_name": "Sam",
            "last_name": "Lee",
            "email": "sam.lee@shared.example.com",
            "phone": "+1-555-999-0001",
        },
        headers=b_ctx,
    )
    assert c_b.status_code == 201

    c_a_dup = client.post(
        "/api/v1/contacts",
        json={
            "first_name": "Other",
            "email": "sam.lee@shared.example.com",
        },
        headers=a_ctx,
    )
    assert c_a_dup.status_code == 409

    # Account in Tenant A cannot link Contact in Tenant B or use Tenant B owner membership.
    acc_a = client.post(
        "/api/v1/accounts",
        json={"name": "Alpha Account"},
        headers=a_ctx,
    ).json()
    b_member_id = client.get(
        f"/api/v1/organizations/{org_b}/members", headers=b_ctx
    ).json()[0]["membership_id"]

    assert (
        client.post(
            "/api/v1/accounts",
            json={"name": "Cross Owner Account", "owner_membership_id": b_member_id},
            headers=a_ctx,
        ).status_code
        == 422
    )
    assert (
        client.post(
            f"/api/v1/accounts/{acc_a['id']}/contacts",
            json={"contact_id": c_b.json()["id"]},
            headers=a_ctx,
        ).status_code
        == 422
    )

    # Cross-tenant reads and writes denied.
    assert client.get(f"/api/v1/accounts/{acc_a['id']}", headers=b_ctx).status_code == 404
    assert (
        client.patch(
            f"/api/v1/accounts/{acc_a['id']}",
            json={"name": "Tampered"},
            headers=b_ctx,
        ).status_code
        == 404
    )
    assert (
        client.get(
            f"/api/v1/contacts/{c_a.json()['id']}",
            headers=b_ctx,
        ).status_code
        == 404
    )
    assert (
        client.get(
            "/api/v1/accounts",
            headers={**b_h, "X-Organization-ID": org_a},
        ).status_code
        == 403
    )

    # Direct DB check: cross-tenant account_contact insertion violates composite FK,
    # and active primary uniqueness index permits at most one active primary contact per Account.
    c_a2 = client.post(
        "/api/v1/contacts",
        json={"first_name": "Jordan", "last_name": "Poe"},
        headers=a_ctx,
    ).json()
    session_gen = db_session_manager.get_session()
    session = next(session_gen)
    try:
        bad_link = AccountContactModel(
            organization_id=org_a,
            account_id=acc_a["id"],
            contact_id=c_b.json()["id"],
            relationship_type="employee",
            is_primary=False,
            status="active",
        )
        session.add(bad_link)
        with pytest.raises(IntegrityError):
            session.flush()
        session.rollback()

        # Insert an ended primary contact (preserved history) plus one active primary contact -> allowed.
        ended_primary = AccountContactModel(
            organization_id=org_a,
            account_id=acc_a["id"],
            contact_id=c_a.json()["id"],
            relationship_type="employee",
            is_primary=True,
            status="ended",
        )
        active_primary = AccountContactModel(
            organization_id=org_a,
            account_id=acc_a["id"],
            contact_id=c_a.json()["id"],
            relationship_type="employee",
            is_primary=True,
            status="active",
        )
        session.add(ended_primary)
        session.add(active_primary)
        session.flush()

        # Second active primary contact on same Account violates ix_account_contacts_active_primary at DB level.
        dup_primary = AccountContactModel(
            organization_id=org_a,
            account_id=acc_a["id"],
            contact_id=c_a2["id"],
            relationship_type="advisor",
            is_primary=True,
            status="active",
        )
        session.add(dup_primary)
        with pytest.raises(IntegrityError):
            session.flush()
        session.rollback()
    finally:
        session_gen.close()


def test_ownership_change_audit_metadata_and_cookie_csrf_origin_on_crm(
    client: TestClient, db_session_manager
) -> None:
    # Register owner & second member; log owner in using browser cookie transport.
    assert (
        client.post(
            "/api/v1/auth/register",
            json={
                "email": "cookie-crm-owner@example.com",
                "full_name": "Cookie Owner",
                "password": "StrongPass123!",
            },
        ).status_code
        == 201
    )
    assert (
        client.post(
            "/api/v1/auth/register",
            json={
                "email": "cookie-crm-rep@example.com",
                "full_name": "Cookie Rep",
                "password": "StrongPass123!",
            },
        ).status_code
        == 201
    )

    login = client.post(
        "/api/v1/auth/login",
        json={"email": "cookie-crm-owner@example.com", "password": "StrongPass123!"},
        headers={"Origin": "http://localhost:3000"},
    )
    assert login.status_code == 200
    assert "access_token" not in login.json()
    csrf_token = client.cookies.get("matrix_csrf_token")
    assert csrf_token

    # Create organization using valid cookie + CSRF + trusted Origin.
    org = client.post(
        "/api/v1/organizations",
        json={"name": "Cookie CRM Org", "industry_key": "logistics"},
        headers={"Origin": "http://localhost:3000", "X-CSRF-Token": csrf_token},
    )
    assert org.status_code == 201
    org_id = org.json()["id"]

    # Add second member to org.
    rep_member = client.post(
        f"/api/v1/organizations/{org_id}/members",
        json={"email": "cookie-crm-rep@example.com", "role_code": "employee"},
        headers={"Origin": "http://localhost:3000", "X-CSRF-Token": csrf_token},
    )
    assert rep_member.status_code == 201
    rep_membership_id = rep_member.json()["membership_id"]

    owner_membership_id = client.get(
        f"/api/v1/organizations/{org_id}/members"
    ).json()[0]["membership_id"]
    if owner_membership_id == rep_membership_id:
        members = client.get(f"/api/v1/organizations/{org_id}/members").json()
        owner_membership_id = [m["membership_id"] for m in members if m["membership_id"] != rep_membership_id][0]

    # Cookie CRM mutations reject missing CSRF token and untrusted Origin (403).
    for path, body in (
        ("/api/v1/teams", {"name": "Blocked Team"}),
        (
            "/api/v1/custom-fields",
            {
                "entity_type": "contact",
                "field_key": "blocked_cf",
                "label": "Blocked",
                "field_type": "text",
            },
        ),
        ("/api/v1/accounts", {"name": "Blocked Account"}),
        ("/api/v1/contacts", {"first_name": "Blocked"}),
    ):
        assert (
            client.post(
                path,
                json=body,
                headers={"Origin": "http://localhost:3000"},
            ).status_code
            == 403
        )
        assert (
            client.post(
                path,
                json=body,
                headers={"Origin": "https://evil.example", "X-CSRF-Token": csrf_token},
            ).status_code
            == 403
        )

    valid_headers = {
        "Origin": "http://localhost:3000",
        "X-CSRF-Token": csrf_token,
        "X-Organization-ID": org_id,
    }

    # Valid cookie + CSRF + trusted Origin succeeds across Teams, Custom Fields, Accounts, Contacts.
    assert (
        client.post(
            "/api/v1/teams", json={"name": "Dispatch"}, headers=valid_headers
        ).status_code
        == 201
    )
    assert (
        client.post(
            "/api/v1/custom-fields",
            json={
                "entity_type": "contact",
                "field_key": "region_code",
                "label": "Region",
                "field_type": "text",
            },
            headers=valid_headers,
        ).status_code
        == 201
    )
    acc = client.post(
        "/api/v1/accounts", json={"name": "Freight Corp"}, headers=valid_headers
    )
    assert acc.status_code == 201
    acc_id = acc.json()["id"]

    contact = client.post(
        "/api/v1/contacts",
        json={"first_name": "Mina", "last_name": "Cho"},
        headers=valid_headers,
    )
    assert contact.status_code == 201
    contact_id = contact.json()["id"]

    # Reassign ownership of Account & Contact and verify previous/new owner audit metadata.
    assert (
        client.patch(
            f"/api/v1/accounts/{acc_id}",
            json={"owner_membership_id": rep_membership_id},
            headers=valid_headers,
        ).status_code
        == 200
    )
    assert (
        client.patch(
            f"/api/v1/contacts/{contact_id}",
            json={"owner_membership_id": rep_membership_id},
            headers=valid_headers,
        ).status_code
        == 200
    )

    session_gen = db_session_manager.get_session()
    session = next(session_gen)
    try:
        acc_event = (
            session.query(AuditEventModel)
            .filter(
                AuditEventModel.organization_id == org_id,
                AuditEventModel.event_type == "crm.account.updated",
                AuditEventModel.target_id == acc_id,
            )
            .first()
        )
        assert acc_event is not None
        assert acc_event.metadata_json["previous_owner_membership_id"] == owner_membership_id
        assert acc_event.metadata_json["new_owner_membership_id"] == rep_membership_id

        contact_event = (
            session.query(AuditEventModel)
            .filter(
                AuditEventModel.organization_id == org_id,
                AuditEventModel.event_type == "crm.contact.updated",
                AuditEventModel.target_id == contact_id,
            )
            .first()
        )
        assert contact_event is not None
        assert contact_event.metadata_json["previous_owner_membership_id"] == owner_membership_id
        assert contact_event.metadata_json["new_owner_membership_id"] == rep_membership_id
    finally:
        session_gen.close()


def test_configurable_duplicate_rules_for_contacts_accounts_and_csrf(
    client: TestClient, db_session_manager
) -> None:
    owner_h = _register_and_login(client, "ca-dup-owner@example.com", "Owner")
    other_h = _register_and_login(client, "ca-dup-other@example.com", "Other Owner")
    org_a = _create_org(client, owner_h, "Contact Account Dup Org A")
    org_b = _create_org(client, other_h, "Contact Account Dup Org B")

    owner_ctx = {**owner_h, "X-Organization-ID": org_a}
    other_ctx = {**other_h, "X-Organization-ID": org_b}

    # By default: contact.phone and account.name are disabled, so shared phone / same account name succeed.
    c1 = client.post(
        "/api/v1/contacts",
        json={"first_name": "Shared", "last_name": "One", "email": "s1@example.com", "phone": "+44 20 7946 0958"},
        headers=owner_ctx,
    )
    assert c1.status_code == 201
    c2 = client.post(
        "/api/v1/contacts",
        json={"first_name": "Shared", "last_name": "Two", "email": "s2@example.com", "phone": "44-207-946-0958"},
        headers=owner_ctx,
    )
    assert c2.status_code == 201

    a1 = client.post("/api/v1/accounts", json={"name": "  Acme   Global LLC "}, headers=owner_ctx)
    assert a1.status_code == 201
    a2 = client.post("/api/v1/accounts", json={"name": "acme global llc"}, headers=owner_ctx)
    assert a2.status_code == 201

    # Cookie + CSRF + Origin validation on PATCH /organizations/{id}/duplicate-rules
    client.post(
        "/api/v1/auth/login",
        json={"email": "ca-dup-owner@example.com", "password": "StrongPass123!"},
    )
    csrf_token = client.cookies.get("matrix_csrf_token")
    assert csrf_token

    # Missing CSRF -> 403
    assert (
        client.patch(
            f"/api/v1/organizations/{org_a}/duplicate-rules",
            json={"rules": [{"entity_type": "contact", "match_field": "phone", "is_enabled": True}]},
            headers={"Origin": "http://localhost:3000"},
        ).status_code
        == 403
    )
    # Untrusted Origin -> 403
    assert (
        client.patch(
            f"/api/v1/organizations/{org_a}/duplicate-rules",
            json={"rules": [{"entity_type": "contact", "match_field": "phone", "is_enabled": True}]},
            headers={"Origin": "https://evil.example", "X-CSRF-Token": csrf_token},
        ).status_code
        == 403
    )
    # Valid Cookie + CSRF + Origin enables contact.phone and account.name
    enable_resp = client.patch(
        f"/api/v1/organizations/{org_a}/duplicate-rules",
        json={
            "rules": [
                {"entity_type": "contact", "match_field": "phone", "is_enabled": True},
                {"entity_type": "account", "match_field": "name", "is_enabled": True},
            ]
        },
        headers={"Origin": "http://localhost:3000", "X-CSRF-Token": csrf_token},
    )
    assert enable_resp.status_code == 200
    client.cookies.clear()

    # Unrelated update on pre-existing c2 & a2 still succeeds.
    assert (
        client.patch(
            f"/api/v1/contacts/{c2.json()['id']}",
            json={"description": "Existing shared phone preserved"},
            headers=owner_ctx,
        ).status_code
        == 200
    )
    assert (
        client.patch(
            f"/api/v1/accounts/{a2.json()['id']}",
            json={"description": "Existing name preserved"},
            headers=owner_ctx,
        ).status_code
        == 200
    )

    # New normalized phone duplicate Contact blocked with 409 DUPLICATE_RECORD
    dup_c = client.post(
        "/api/v1/contacts",
        json={"first_name": "Blocked", "last_name": "Contact", "email": "s3@example.com", "phone": "442079460958"},
        headers=owner_ctx,
    )
    assert dup_c.status_code == 409
    assert dup_c.json()["error"]["code"] == "DUPLICATE_RECORD"
    assert dup_c.json()["error"]["details"] == {"entity_type": "contact", "match_field": "phone"}

    # Updating c2's phone to a unique phone succeeds, then updating back to c1's phone fails 409.
    assert (
        client.patch(
            f"/api/v1/contacts/{c2.json()['id']}",
            json={"phone": "+44 20 7946 0000"},
            headers=owner_ctx,
        ).status_code
        == 200
    )
    assert (
        client.patch(
            f"/api/v1/contacts/{c2.json()['id']}",
            json={"phone": "44 (207) 946-0958"},
            headers=owner_ctx,
        ).status_code
        == 409
    )

    # New normalized name duplicate Account blocked on create & update
    dup_a = client.post(
        "/api/v1/accounts",
        json={"name": "ACME   GLOBAL   LLC"},
        headers=owner_ctx,
    )
    assert dup_a.status_code == 409
    assert dup_a.json()["error"]["code"] == "DUPLICATE_RECORD"
    assert dup_a.json()["error"]["details"] == {"entity_type": "account", "match_field": "name"}

    assert (
        client.patch(
            f"/api/v1/accounts/{a2.json()['id']}",
            json={"name": "Beta Unique Corp"},
            headers=owner_ctx,
        ).status_code
        == 200
    )
    assert (
        client.patch(
            f"/api/v1/accounts/{a2.json()['id']}",
            json={"name": "acme   global   llc"},
            headers=owner_ctx,
        ).status_code
        == 409
    )

    # Archiving c1 & a1 allows new active Contact / Account with those normalized values
    assert client.post(f"/api/v1/contacts/{c1.json()['id']}/archive", headers=owner_ctx).status_code == 200
    assert client.post(f"/api/v1/accounts/{a1.json()['id']}/archive", headers=owner_ctx).status_code == 200
    # After archiving c1, update or recreate for c1's values works (since c2 had changed away from c1's phone)
    assert (
        client.post(
            "/api/v1/contacts",
            json={"first_name": "Reopened", "last_name": "Contact", "email": "s1@example.com", "phone": "+44 20 7946 0958"},
            headers=owner_ctx,
        ).status_code
        == 201
    )
    assert (
        client.post(
            "/api/v1/accounts",
            json={"name": "Acme Global LLC"},
            headers=owner_ctx,
        ).status_code
        == 201
    )

    # Tenant B remains unaffected
    assert (
        client.post(
            "/api/v1/contacts",
            json={"first_name": "OtherTenant", "email": "s1@example.com", "phone": "+44 20 7946 0958"},
            headers=other_ctx,
        ).status_code
        == 201
    )
    assert (
        client.post(
            "/api/v1/accounts",
            json={"name": "Acme Global LLC"},
            headers=other_ctx,
        ).status_code
        == 201
    )

    # Disabling baseline mandatory contact.email rejected with 422
    assert (
        client.patch(
            f"/api/v1/organizations/{org_a}/duplicate-rules",
            json={"rules": [{"entity_type": "contact", "match_field": "email", "is_enabled": False}]},
            headers=owner_ctx,
        ).status_code
        == 422
    )


def test_slice2b1_concurrent_duplicate_prevention_and_account_normalization_parity(
    tmp_path,
) -> None:
    """Verify concurrent duplicate rejection and lock-ordering across all 5 criteria.

    Uses a file-backed SQLite database for separate multi-threaded sessions:
    - Lead/Contact email uniqueness is enforced atomically by SQLite/PostgreSQL partial unique indexes.
    - Lead phone, Contact phone, and Account normalized_name use lock_organization_for_update BEFORE
      reading duplicate rules or active rows; on PostgreSQL this compiles to `SELECT ... FOR UPDATE`
      to serialize concurrent READ COMMITTED transactions, simulated via a per-test mutex over
      lock_organization_for_update in SQLite.
    """
    from concurrent.futures import ThreadPoolExecutor
    import threading
    from sqlalchemy import create_engine, event, select
    from sqlalchemy.dialects import postgresql
    from sqlalchemy.orm import sessionmaker

    from backend.modules.crm.application.crm_service import CrmService
    from backend.modules.crm.application.duplicate_rule_service import DuplicateRuleService
    from backend.modules.crm.application.lead_service import LeadService
    from backend.modules.crm.domain.validators import normalize_account_name
    from backend.modules.identity_access.adapters.models import UserModel
    from backend.modules.organization.adapters.models import OrganizationModel
    from backend.modules.organization.adapters.repositories import (
        SqlAlchemyOrganizationRepository,
    )
    from backend.platform.authorization import permissions_for_role
    from backend.platform.context import TenantContext
    from backend.platform.errors import ConflictError
    from backend.platform.persistence.database import Base

    # 1) Verify PostgreSQL DDL emits SELECT ... FOR UPDATE and whitespace-safe backfill parity.
    pg_sql = str(
        select(OrganizationModel)
        .where(OrganizationModel.id == "00000000-0000-0000-0000-000000000001")
        .with_for_update()
        .compile(dialect=postgresql.dialect())
    )
    assert "FOR UPDATE" in pg_sql
    assert normalize_account_name(" \t Acme \n  Industries  ") == "acme industries"

    db_file = tmp_path / "concurrency_race.db"
    engine = create_engine(
        f"sqlite+pysqlite:///{db_file}",
        connect_args={"check_same_thread": False, "timeout": 10},
    )

    @event.listens_for(engine, "connect")
    def _fk(dbapi_conn, _rec) -> None:
        cur = dbapi_conn.cursor()
        cur.execute("PRAGMA foreign_keys=ON")
        cur.execute("PRAGMA journal_mode=WAL")
        cur.close()

    Base.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine, autocommit=False, autoflush=False, expire_on_commit=False)

    seed_session = session_factory()
    try:
        user = UserModel(email="race-owner@example.com", full_name="Race Owner", password_hash="x")
        seed_session.add(user)
        seed_session.flush()
        org_repo = SqlAlchemyOrganizationRepository(seed_session)
        org, membership = org_repo.create_with_owner(
            name="Race Org", slug="race-org", industry_key="saas", owner_user_id=user.id
        )
        seed_session.commit()
        ctx = TenantContext(
            organization_id=org.id,
            membership_id=membership.id,
            role_code="owner",
            permissions=permissions_for_role("owner"),
        )
        actor_id = user.id

        DuplicateRuleService(seed_session).update_rules(
            ctx,
            actor_user_id=actor_id,
            correlation_id="race-enable",
            updates=[
                ("lead", "phone", True),
                ("contact", "phone", True),
                ("account", "name", True),
            ],
        )
    finally:
        seed_session.close()

    # 2) Assert lock_organization_for_update executes BEFORE get_enabled_fields_for_entity.
    call_order: list[str] = []
    orig_lock = SqlAlchemyOrganizationRepository.lock_organization_for_update
    orig_rules = DuplicateRuleService.get_enabled_fields_for_entity

    def spy_lock(self, tenant_context: TenantContext) -> None:
        call_order.append("lock")
        return orig_lock(self, tenant_context)

    def spy_rules(self, tenant_context: TenantContext, *, entity_type: str) -> set[str]:
        call_order.append(f"rules:{entity_type}")
        return orig_rules(self, tenant_context, entity_type=entity_type)

    SqlAlchemyOrganizationRepository.lock_organization_for_update = spy_lock  # type: ignore[method-assign]
    DuplicateRuleService.get_enabled_fields_for_entity = spy_rules  # type: ignore[method-assign]
    try:
        s_ord = session_factory()
        try:
            call_order.clear()
            acc = CrmService(s_ord).create_account(
                ctx, actor_user_id=actor_id, correlation_id="ord-1", name="Lock Order Co"
            ).account
            assert call_order[:2] == ["lock", "rules:account"]

            call_order.clear()
            con = CrmService(s_ord).create_contact(
                ctx, actor_user_id=actor_id, correlation_id="ord-2", first_name="Ord", phone="+1 555 811 2200"
            ).contact
            assert call_order[:2] == ["lock", "rules:contact"]

            call_order.clear()
            lead = LeadService(s_ord).create_lead(
                ctx, actor_user_id=actor_id, correlation_id="ord-3", first_name="Ord", phone="+1 555 811 2201"
            ).lead
            assert call_order[:2] == ["lock", "rules:lead"]

            # Also verify update_* acquires lock BEFORE reading enabled_rules.
            call_order.clear()
            CrmService(s_ord).update_account(
                ctx,
                actor_user_id=actor_id,
                correlation_id="ord-4",
                account_id=acc.id,
                fields_set={"name"},
                name="Lock OrderRenamed",
            )
            assert call_order[:2] == ["lock", "rules:account"]

            call_order.clear()
            CrmService(s_ord).update_contact(
                ctx,
                actor_user_id=actor_id,
                correlation_id="ord-5",
                contact_id=con.id,
                fields_set={"phone"},
                phone="+1 555 811 2299",
            )
            assert call_order[:2] == ["lock", "rules:contact"]

            call_order.clear()
            LeadService(s_ord).update_lead(
                ctx,
                actor_user_id=actor_id,
                correlation_id="ord-6",
                lead_id=lead.id,
                fields_set={"phone"},
                phone="+1 555 811 2298",
            )
            assert call_order[:2] == ["lock", "rules:lead"]
        finally:
            s_ord.close()
    finally:
        SqlAlchemyOrganizationRepository.lock_organization_for_update = orig_lock  # type: ignore[method-assign]
        DuplicateRuleService.get_enabled_fields_for_entity = orig_rules  # type: ignore[method-assign]

    # 3) Concurrent two-thread race tests across all 5 criteria using serialized org lock simulation.
    org_mutex = threading.Lock()

    def _run_concurrent_pair(fn_a, fn_b):
        barrier = threading.Barrier(2)

        def _invoke(fn):
            sess = session_factory()
            try:
                barrier.wait(timeout=5)
                with org_mutex:
                    fn(sess)
                    return "ok"
            except ConflictError as exc:
                assert exc.code == "DUPLICATE_RECORD"
                return ("conflict", exc.details)
            finally:
                sess.close()

        with ThreadPoolExecutor(max_workers=2) as pool:
            f1 = pool.submit(_invoke, fn_a)
            f2 = pool.submit(_invoke, fn_b)
            return [f1.result(), f2.result()]

    # Lead email race (also protected by DB unique index)
    res_le = _run_concurrent_pair(
        lambda s: LeadService(s).create_lead(
            ctx, actor_user_id=actor_id, correlation_id="r-le1", first_name="A", email="RACE.LEAD@example.com"
        ),
        lambda s: LeadService(s).create_lead(
            ctx, actor_user_id=actor_id, correlation_id="r-le2", first_name="B", email="race.lead@example.com"
        ),
    )
    assert res_le.count("ok") == 1
    assert ("conflict", {"entity_type": "lead", "match_field": "email"}) in res_le

    # Lead phone race
    res_lp = _run_concurrent_pair(
        lambda s: LeadService(s).create_lead(
            ctx, actor_user_id=actor_id, correlation_id="r-lp1", first_name="A", phone="+1 (555) 700-1111"
        ),
        lambda s: LeadService(s).create_lead(
            ctx, actor_user_id=actor_id, correlation_id="r-lp2", first_name="B", phone="1-555-700-1111"
        ),
    )
    assert res_lp.count("ok") == 1
    assert ("conflict", {"entity_type": "lead", "match_field": "phone"}) in res_lp

    # Contact email race
    res_ce = _run_concurrent_pair(
        lambda s: CrmService(s).create_contact(
            ctx, actor_user_id=actor_id, correlation_id="r-ce1", first_name="A", email="RACE.CON@example.com"
        ),
        lambda s: CrmService(s).create_contact(
            ctx, actor_user_id=actor_id, correlation_id="r-ce2", first_name="B", email="race.con@example.com"
        ),
    )
    assert res_ce.count("ok") == 1
    assert ("conflict", {"entity_type": "contact", "match_field": "email"}) in res_ce

    # Contact phone race
    res_cp = _run_concurrent_pair(
        lambda s: CrmService(s).create_contact(
            ctx, actor_user_id=actor_id, correlation_id="r-cp1", first_name="A", phone="+1 (555) 700-2222"
        ),
        lambda s: CrmService(s).create_contact(
            ctx, actor_user_id=actor_id, correlation_id="r-cp2", first_name="B", phone="15557002222"
        ),
    )
    assert res_cp.count("ok") == 1
    assert ("conflict", {"entity_type": "contact", "match_field": "phone"}) in res_cp

    # Account normalized_name race
    res_an = _run_concurrent_pair(
        lambda s: CrmService(s).create_account(
            ctx, actor_user_id=actor_id, correlation_id="r-an1", name="  Quantum   Systems LLC "
        ),
        lambda s: CrmService(s).create_account(
            ctx, actor_user_id=actor_id, correlation_id="r-an2", name="quantum systems llc"
        ),
    )
    assert res_an.count("ok") == 1
    assert ("conflict", {"entity_type": "account", "match_field": "name"}) in res_an

    engine.dispose()
