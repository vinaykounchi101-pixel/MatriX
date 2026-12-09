"""Regression tests for shared organization locking across duplicate-rule mutations and CRM writes (Slice 2B.2).

Note on database dialect semantics:
    Automated tests execute against SQLite (`PRAGMA foreign_keys=ON`), which does not enforce
    row-level `SELECT ... FOR UPDATE` locks. These tests therefore verify:
    1. Exact lock acquisition order across `DuplicateRuleService.update_rules` and all CRM
       create/update paths (lock acquired strictly BEFORE reading/modifying rules or CRM rows).
    2. PostgreSQL `FOR UPDATE` SQL emission via `sqlalchemy.dialects.postgresql`.
    3. Concurrent rule-toggle vs. CRM-create outcome behavior across separate sessions when
       transactions are ordered through the shared `lock_organization_for_update` protocol.
    Live PostgreSQL `READ COMMITTED` execution remains deferred until `DATABASE_URL` is configured.
"""

from __future__ import annotations

import threading
from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine, event, select
from sqlalchemy.dialects import postgresql
from sqlalchemy.orm import sessionmaker

from backend.modules.crm.adapters.crm_repository import SqlAlchemyCrmRepository
from backend.modules.crm.adapters.duplicate_rule_repository import (
    SqlAlchemyDuplicateRuleRepository,
)
from backend.modules.crm.application.crm_service import CrmService
from backend.modules.crm.application.duplicate_rule_service import DuplicateRuleService
from backend.modules.crm.application.lead_service import LeadService
from backend.modules.identity_access.adapters.models import UserModel
from backend.modules.organization.adapters.models import OrganizationModel
from backend.modules.organization.adapters.repositories import (
    SqlAlchemyOrganizationRepository,
)
from backend.platform.authorization import permissions_for_role
from backend.platform.context import TenantContext
from backend.platform.errors import ConflictError
from backend.platform.persistence.database import Base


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
        json={"name": name, "industry_key": "saas"},
        headers=auth_headers,
    )
    assert res.status_code == 201
    return res.json()["id"]


def test_duplicate_rule_mutations_and_crm_writes_share_lock_before_reads(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify PATCH /duplicate-rules and all CRM create/update paths lock the org BEFORE reading rules/rows."""
    pg_sql = str(
        select(OrganizationModel)
        .where(OrganizationModel.id == "00000000-0000-0000-0000-000000000001")
        .with_for_update()
        .compile(dialect=postgresql.dialect())
    )
    assert "FOR UPDATE" in pg_sql

    owner_h = _register_and_login(client, "lock-owner@example.com", "Lock Owner")
    org_id = _create_org(client, owner_h, "Lock Protocol Org")
    owner_ctx = {**owner_h, "X-Organization-ID": org_id}

    events: list[tuple[str, str]] = []

    orig_lock = SqlAlchemyOrganizationRepository.lock_organization_for_update
    orig_list_rules = SqlAlchemyDuplicateRuleRepository.list_rules
    orig_upsert_rule = SqlAlchemyDuplicateRuleRepository.upsert_rule
    orig_get_lead_email = SqlAlchemyCrmRepository.get_active_lead_by_email
    orig_get_contact_email = SqlAlchemyCrmRepository.get_active_contact_by_email
    orig_get_account_name = SqlAlchemyCrmRepository.get_active_account_by_normalized_name
    orig_get_account_by_id = SqlAlchemyCrmRepository.get_account_by_id
    orig_get_contact_by_id = SqlAlchemyCrmRepository.get_contact_by_id
    orig_get_lead_by_id = SqlAlchemyCrmRepository.get_lead_by_id

    def _spy_lock(self, tenant_ctx: TenantContext) -> None:
        events.append(("lock_org", tenant_ctx.organization_id))
        return orig_lock(self, tenant_ctx)

    def _spy_list_rules(self, tenant_ctx: TenantContext):
        events.append(("read_rules", tenant_ctx.organization_id))
        return orig_list_rules(self, tenant_ctx)

    def _spy_upsert_rule(self, tenant_ctx: TenantContext, **kwargs):
        events.append(("upsert_rule", f"{kwargs['entity_type']}.{kwargs['match_field']}"))
        return orig_upsert_rule(self, tenant_ctx, **kwargs)

    def _spy_get_lead_email(self, tenant_ctx: TenantContext, email: str, **kwargs):
        events.append(("lookup_lead_email", tenant_ctx.organization_id))
        return orig_get_lead_email(self, tenant_ctx, email, **kwargs)

    def _spy_get_contact_email(self, tenant_ctx: TenantContext, email: str, **kwargs):
        events.append(("lookup_contact_email", tenant_ctx.organization_id))
        return orig_get_contact_email(self, tenant_ctx, email, **kwargs)

    def _spy_get_account_name(self, tenant_ctx: TenantContext, norm_name: str, **kwargs):
        events.append(("lookup_account_name", tenant_ctx.organization_id))
        return orig_get_account_name(self, tenant_ctx, norm_name, **kwargs)

    def _spy_get_account_by_id(self, tenant_ctx: TenantContext, account_id: str):
        events.append(("read_account", account_id))
        return orig_get_account_by_id(self, tenant_ctx, account_id)

    def _spy_get_contact_by_id(self, tenant_ctx: TenantContext, contact_id: str):
        events.append(("read_contact", contact_id))
        return orig_get_contact_by_id(self, tenant_ctx, contact_id)

    def _spy_get_lead_by_id(self, tenant_ctx: TenantContext, lead_id: str):
        events.append(("read_lead", lead_id))
        return orig_get_lead_by_id(self, tenant_ctx, lead_id)

    monkeypatch.setattr(SqlAlchemyOrganizationRepository, "lock_organization_for_update", _spy_lock)
    monkeypatch.setattr(SqlAlchemyDuplicateRuleRepository, "list_rules", _spy_list_rules)
    monkeypatch.setattr(SqlAlchemyDuplicateRuleRepository, "upsert_rule", _spy_upsert_rule)
    monkeypatch.setattr(SqlAlchemyCrmRepository, "get_active_lead_by_email", _spy_get_lead_email)
    monkeypatch.setattr(SqlAlchemyCrmRepository, "get_active_contact_by_email", _spy_get_contact_email)
    monkeypatch.setattr(SqlAlchemyCrmRepository, "get_active_account_by_normalized_name", _spy_get_account_name)
    monkeypatch.setattr(SqlAlchemyCrmRepository, "get_account_by_id", _spy_get_account_by_id)
    monkeypatch.setattr(SqlAlchemyCrmRepository, "get_contact_by_id", _spy_get_contact_by_id)
    monkeypatch.setattr(SqlAlchemyCrmRepository, "get_lead_by_id", _spy_get_lead_by_id)

    # 1) PATCH /duplicate-rules acquires org lock strictly before reading or modifying rule rows.
    events.clear()
    rule_res = client.patch(
        f"/api/v1/organizations/{org_id}/duplicate-rules",
        json={
            "rules": [
                {"entity_type": "lead", "match_field": "phone", "is_enabled": True},
                {"entity_type": "contact", "match_field": "phone", "is_enabled": True},
                {"entity_type": "account", "match_field": "name", "is_enabled": True},
            ]
        },
        headers=owner_ctx,
    )
    assert rule_res.status_code == 200
    assert events[0] == ("lock_org", org_id)
    assert events[1] == ("read_rules", org_id)
    assert ("upsert_rule", "lead.phone") in events
    assert events.index(("lock_org", org_id)) < events.index(("read_rules", org_id))
    assert events.index(("lock_org", org_id)) < events.index(("upsert_rule", "lead.phone"))

    # 2) Creating Lead, Contact, Account locks org BEFORE reading rules or checking duplicates.
    events.clear()
    lead = client.post(
        "/api/v1/leads",
        json={"first_name": "LockLead", "email": "locklead@example.com", "phone": "+1 555 200 1000"},
        headers=owner_ctx,
    )
    assert lead.status_code == 201
    assert events[0] == ("lock_org", org_id)
    assert events.index(("lock_org", org_id)) < events.index(("read_rules", org_id))
    assert events.index(("read_rules", org_id)) < events.index(("lookup_lead_email", org_id))

    events.clear()
    contact = client.post(
        "/api/v1/contacts",
        json={"first_name": "LockContact", "email": "lockcon@example.com", "phone": "+1 555 200 1001"},
        headers=owner_ctx,
    )
    assert contact.status_code == 201
    assert events[0] == ("lock_org", org_id)
    assert events.index(("lock_org", org_id)) < events.index(("read_rules", org_id))
    assert events.index(("read_rules", org_id)) < events.index(("lookup_contact_email", org_id))

    events.clear()
    account = client.post(
        "/api/v1/accounts",
        json={"name": "Lock Protocol Co"},
        headers=owner_ctx,
    )
    assert account.status_code == 201
    assert events[0] == ("lock_org", org_id)
    assert events.index(("lock_org", org_id)) < events.index(("read_rules", org_id))
    assert events.index(("read_rules", org_id)) < events.index(("lookup_account_name", org_id))

    # 3) Updating Lead/Contact/Account duplicate-sensitive fields locks org BEFORE reading target row or rules.
    lead_id = lead.json()["id"]
    contact_id = contact.json()["id"]
    account_id = account.json()["id"]

    events.clear()
    assert (
        client.patch(
            f"/api/v1/leads/{lead_id}",
            json={"email": "locklead2@example.com"},
            headers=owner_ctx,
        ).status_code
        == 200
    )
    assert events[0] == ("lock_org", org_id)
    assert events.index(("lock_org", org_id)) < events.index(("read_lead", lead_id))
    assert events.index(("lock_org", org_id)) < events.index(("read_rules", org_id))

    events.clear()
    assert (
        client.patch(
            f"/api/v1/contacts/{contact_id}",
            json={"email": "lockcon2@example.com"},
            headers=owner_ctx,
        ).status_code
        == 200
    )
    assert events[0] == ("lock_org", org_id)
    assert events.index(("lock_org", org_id)) < events.index(("read_contact", contact_id))
    assert events.index(("lock_org", org_id)) < events.index(("read_rules", org_id))

    events.clear()
    assert (
        client.patch(
            f"/api/v1/accounts/{account_id}",
            json={"name": "Lock Protocol Renamed"},
            headers=owner_ctx,
        ).status_code
        == 200
    )
    assert events[0] == ("lock_org", org_id)
    assert events.index(("lock_org", org_id)) < events.index(("read_account", account_id))
    assert events.index(("lock_org", org_id)) < events.index(("read_rules", org_id))

    # 4) Even when all optional rules are disabled, CRM writes STILL acquire the shared org lock first
    # so a concurrent rule-enable cannot slip between rule evaluation and insert.
    assert (
        client.patch(
            f"/api/v1/organizations/{org_id}/duplicate-rules",
            json={
                "rules": [
                    {"entity_type": "lead", "match_field": "phone", "is_enabled": False},
                    {"entity_type": "contact", "match_field": "phone", "is_enabled": False},
                    {"entity_type": "account", "match_field": "name", "is_enabled": False},
                ]
            },
            headers=owner_ctx,
        ).status_code
        == 200
    )
    events.clear()
    assert client.post("/api/v1/accounts", json={"name": "Shared Name Ok"}, headers=owner_ctx).status_code == 201
    assert events[0] == ("lock_org", org_id)
    assert events.index(("lock_org", org_id)) < events.index(("read_rules", org_id))


def test_concurrent_rule_enable_disable_interleaving_with_crm_writes(
    tmp_path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify correct outcomes across both serialization orders of rule-toggle vs CRM creation.

    Uses a file-backed SQLite DB with separate sessions and simulates PostgreSQL `FOR UPDATE`
    row-lock serialization via an explicit lock hook inside `lock_organization_for_update` so
    both interleavings can be deterministically exercised without claiming native SQLite `FOR UPDATE`.
    """
    db_file = tmp_path / "rule_crm_interleave.db"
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

    seed = session_factory()
    try:
        user_a = UserModel(email="interleave-a@example.com", full_name="Owner A", password_hash="x")
        user_b = UserModel(email="interleave-b@example.com", full_name="Owner B", password_hash="x")
        seed.add_all([user_a, user_b])
        seed.flush()
        org_repo = SqlAlchemyOrganizationRepository(seed)
        org_a, mem_a = org_repo.create_with_owner(
            name="Org A", slug="interleave-org-a", industry_key="saas", owner_user_id=user_a.id
        )
        org_b, mem_b = org_repo.create_with_owner(
            name="Org B", slug="interleave-org-b", industry_key="saas", owner_user_id=user_b.id
        )
        seed.commit()
        ctx_a = TenantContext(
            organization_id=org_a.id,
            membership_id=mem_a.id,
            role_code="owner",
            permissions=permissions_for_role("owner"),
        )
        ctx_b = TenantContext(
            organization_id=org_b.id,
            membership_id=mem_b.id,
            role_code="owner",
            permissions=permissions_for_role("owner"),
        )
        uid_a = user_a.id
        uid_b = user_b.id
    finally:
        seed.close()

    # Seed existing Lead/Contact/Account in Org A with defaults (phone/account.name disabled).
    s0 = session_factory()
    try:
        LeadService(s0).create_lead(
            ctx_a,
            actor_user_id=uid_a,
            correlation_id="seed-l1",
            first_name="Existing",
            email="existing-lead@example.com",
            phone="+1 (555) 888-1000",
        )
        CrmService(s0).create_contact(
            ctx_a,
            actor_user_id=uid_a,
            correlation_id="seed-c1",
            first_name="Existing",
            email="existing-con@example.com",
            phone="+44 20 7946 0100",
        )
        CrmService(s0).create_account(
            ctx_a,
            actor_user_id=uid_a,
            correlation_id="seed-a1",
            name="Apex Robotics LLC",
        )
    finally:
        s0.close()

    # Simulate PostgreSQL per-org row lock across two threads + verify handoff via Event.
    per_org_locks: dict[str, threading.Lock] = {
        ctx_a.organization_id: threading.Lock(),
        ctx_b.organization_id: threading.Lock(),
    }
    orig_lock = SqlAlchemyOrganizationRepository.lock_organization_for_update
    lock_acquired_event: dict[str, threading.Event] = {}

    def _locking_protocol(self, tenant_ctx: TenantContext) -> None:
        org_lock = per_org_locks[tenant_ctx.organization_id]
        org_lock.acquire()
        self._session.info["_held_org_lock"] = org_lock
        ev = lock_acquired_event.get(tenant_ctx.organization_id)
        if ev is not None:
            ev.set()
        orig_lock(self, tenant_ctx)

    def _release_session_lock(sess) -> None:
        held = sess.info.pop("_held_org_lock", None)
        if held is not None and held.locked():
            held.release()

    monkeypatch.setattr(SqlAlchemyOrganizationRepository, "lock_organization_for_update", _locking_protocol)

    # Interleaving 1: update_rules enables `lead.phone` FIRST while create_lead is waiting on org lock.
    # create_lead must read the newly committed `lead.phone = True` and fail with 409 DUPLICATE_RECORD.
    ev1 = threading.Event()
    lock_acquired_event[ctx_a.organization_id] = ev1
    results_1: dict[str, object] = {}

    def _enable_lead_phone():
        sess = session_factory()
        try:
            DuplicateRuleService(sess).update_rules(
                ctx_a,
                actor_user_id=uid_a,
                correlation_id="race-en-1",
                updates=[("lead", "phone", True)],
            )
            results_1["rule"] = "committed"
        finally:
            _release_session_lock(sess)
            sess.close()

    def _create_dup_phone_lead():
        assert ev1.wait(timeout=5)
        sess = session_factory()
        try:
            LeadService(sess).create_lead(
                ctx_a,
                actor_user_id=uid_a,
                correlation_id="race-en-2",
                first_name="BlockedAfterEnable",
                email="new-lead-email@example.com",
                phone="1-555-888-1000",
            )
            results_1["lead"] = "created"
        except ConflictError as exc:
            results_1["lead"] = (exc.code, exc.details)
        finally:
            _release_session_lock(sess)
            sess.close()

    t_rule = threading.Thread(target=_enable_lead_phone)
    t_lead = threading.Thread(target=_create_dup_phone_lead)
    t_rule.start()
    t_lead.start()
    t_rule.join(timeout=5)
    t_lead.join(timeout=5)
    assert results_1["rule"] == "committed"
    assert results_1["lead"] == ("DUPLICATE_RECORD", {"entity_type": "lead", "match_field": "phone"})

    # Org B stays completely unaffected (different tenant & separate lock).
    sb = session_factory()
    try:
        LeadService(sb).create_lead(
            ctx_b,
            actor_user_id=uid_b,
            correlation_id="org-b-ok",
            first_name="OrgBLead",
            email="existing-lead@example.com",
            phone="1-555-888-1000",
        )
    finally:
        _release_session_lock(sb)
        sb.close()

    # Interleaving 2: update_rules enables `account.name`, then update_rules disables `account.name` FIRST
    # while create_account with matching normalized name waits on org lock; create_account must succeed.
    s_en_acc = session_factory()
    try:
        DuplicateRuleService(s_en_acc).update_rules(
            ctx_a,
            actor_user_id=uid_a,
            correlation_id="en-acc",
            updates=[("account", "name", True)],
        )
    finally:
        _release_session_lock(s_en_acc)
        s_en_acc.close()

    ev2 = threading.Event()
    lock_acquired_event[ctx_a.organization_id] = ev2
    results_2: dict[str, object] = {}

    def _disable_account_name():
        sess = session_factory()
        try:
            DuplicateRuleService(sess).update_rules(
                ctx_a,
                actor_user_id=uid_a,
                correlation_id="race-dis-1",
                updates=[("account", "name", False)],
            )
            results_2["rule"] = "disabled"
        finally:
            _release_session_lock(sess)
            sess.close()

    def _create_same_name_account():
        assert ev2.wait(timeout=5)
        sess = session_factory()
        try:
            res = CrmService(sess).create_account(
                ctx_a,
                actor_user_id=uid_a,
                correlation_id="race-dis-2",
                name="  apex   robotics llc ",
            )
            results_2["account"] = res.account.id
        except ConflictError as exc:
            results_2["account"] = (exc.code, exc.details)
        finally:
            _release_session_lock(sess)
            sess.close()

    t_dis = threading.Thread(target=_disable_account_name)
    t_acc = threading.Thread(target=_create_same_name_account)
    t_dis.start()
    t_acc.start()
    t_dis.join(timeout=5)
    t_acc.join(timeout=5)
    assert results_2["rule"] == "disabled"
    assert isinstance(results_2["account"], str)

    # Interleaving 3: create_contact wins lock BEFORE update_rules disables contact.phone -> create_contact
    # must reject duplicate under old enabled rule, and update_rules then commits disabling cleanly.
    s_en_con = session_factory()
    try:
        DuplicateRuleService(s_en_con).update_rules(
            ctx_a,
            actor_user_id=uid_a,
            correlation_id="en-con",
            updates=[("contact", "phone", True)],
        )
    finally:
        _release_session_lock(s_en_con)
        s_en_con.close()

    ev3 = threading.Event()
    lock_acquired_event[ctx_a.organization_id] = ev3
    results_3: dict[str, object] = {}

    def _create_dup_contact_first():
        sess = session_factory()
        try:
            CrmService(sess).create_contact(
                ctx_a,
                actor_user_id=uid_a,
                correlation_id="race-con-1",
                first_name="BlockedBeforeDisable",
                email="fresh-con@example.com",
                phone="44-207-946-0100",
            )
            results_3["contact"] = "created"
        except ConflictError as exc:
            results_3["contact"] = (exc.code, exc.details)
        finally:
            _release_session_lock(sess)
            sess.close()

    def _disable_contact_phone_second():
        assert ev3.wait(timeout=5)
        sess = session_factory()
        try:
            DuplicateRuleService(sess).update_rules(
                ctx_a,
                actor_user_id=uid_a,
                correlation_id="race-con-2",
                updates=[("contact", "phone", False)],
            )
            results_3["rule"] = "disabled"
        finally:
            _release_session_lock(sess)
            sess.close()

    t_con = threading.Thread(target=_create_dup_contact_first)
    t_rule_dis = threading.Thread(target=_disable_contact_phone_second)
    t_con.start()
    t_rule_dis.start()
    t_con.join(timeout=5)
    t_rule_dis.join(timeout=5)
    assert results_3["contact"] == ("DUPLICATE_RECORD", {"entity_type": "contact", "match_field": "phone"})
    assert results_3["rule"] == "disabled"

    # Once disabled, creating with same normalized phone succeeds.
    s_after = session_factory()
    try:
        created = CrmService(s_after).create_contact(
            ctx_a,
            actor_user_id=uid_a,
            correlation_id="after-dis",
            first_name="AllowedAfterDisable",
            email="fresh-con2@example.com",
            phone="44-207-946-0100",
        )
        assert created.contact.id
    finally:
        _release_session_lock(s_after)
        s_after.close()

    engine.dispose()
