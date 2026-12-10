# MatriX — Migration 0009 Security Design Review (`20261210_0009_supabase_security_lockdown.py`)

**Review Date:** 2026-12-10  
**Migration File:** [`backend/migrations/versions/20261210_0009_supabase_security_lockdown.py`](file:///e:/Projects/MatriX/backend/migrations/versions/20261210_0009_supabase_security_lockdown.py)  
**Parent Revision:** `20261210_0008`  
**Target Report Path:** [`docs/reports/MATRIX_MIGRATION_0009_SECURITY_DESIGN_REVIEW.md`](file:///e:/Projects/MatriX/docs/reports/MATRIX_MIGRATION_0009_SECURITY_DESIGN_REVIEW.md)

---

## Completion Status: **READY FOR MIGRATION REVIEW**

**Execution Confirmation:** **No database writes, live permission changes, or migrations were executed during this design and validation task.** Live Supabase remains untouched (`0` tables in `public`). Only migration `20261210_0009`, its offline SQL unit test, and this design review report were created/updated. Revisions `20261209_0001` through `20261210_0008` were not modified.

---

## 1. Exact Objects and Privileges Affected

All operations in `20261210_0009` are **guarded by `if op.get_context().dialect.name == "postgresql":`** and conditionally check `pg_roles` for Supabase roles (`anon`, `authenticated`, `service_role`) so local non-Supabase PostgreSQL development and isolated SQLite tests continue operating cleanly.

| Object Scope | Target Roles | Upgrade Action (`0008` → `0009`) | Downgrade Action (`0009` → `0008`) |
|---|---|---|---|
| **Future `public` Tables, Sequences, Functions created by `current_user`** (`postgres`) | `PUBLIC`, `anon`, `authenticated`, `service_role` | `ALTER DEFAULT PRIVILEGES FOR ROLE <current_user> IN SCHEMA public REVOKE ALL ON TABLES / SEQUENCES / FUNCTIONS FROM ...` | Restores `GRANT ALL ON TABLES / SEQUENCES / FUNCTIONS` to `anon`, `authenticated`, `service_role` (when those roles exist in `pg_roles`) |
| **Existing `public` Sequences & Functions** | `PUBLIC`, `anon`, `authenticated`, `service_role` | `REVOKE ALL ON ALL SEQUENCES IN SCHEMA public FROM ...` & `REVOKE ALL ON ALL FUNCTIONS IN SCHEMA public FROM ...` | Restores `GRANT ALL ON ALL SEQUENCES / FUNCTIONS IN SCHEMA public` to `anon`, `authenticated`, `service_role` |
| **17 MatriX Tables (`public.*`)** (`users`, `organizations`, `organization_memberships`, `refresh_tokens`, `audit_events`, `teams`, `team_memberships`, `accounts`, `contacts`, `account_contacts`, `leads`, `custom_field_definitions`, `custom_field_values`, `crm_duplicate_rules`, `pipelines`, `pipeline_stages`, `opportunities`) | `PUBLIC`, `anon`, `authenticated`, `service_role` | `REVOKE ALL ON TABLE public.<tbl> FROM ...` | Restores `GRANT ALL ON TABLE public.<tbl>` to `anon`, `authenticated`, `service_role` (without dropping or altering rows) |
| **`public.alembic_version`** (if `to_regclass('public.alembic_version') IS NOT NULL`) | `PUBLIC`, `anon`, `authenticated`, `service_role` | `REVOKE ALL ON TABLE public.alembic_version FROM ...` | Restores `GRANT ALL ON TABLE public.alembic_version` to `anon`, `authenticated`, `service_role` |
| **`public.prevent_audit_events_mutation()`** | `PUBLIC`, `anon`, `authenticated`, `service_role` | Created as PL/pgSQL trigger function + explicit `REVOKE ALL ON FUNCTION ...` | Dropped via `DROP FUNCTION IF EXISTS` after dropping triggers |

*PostgreSQL-specific assumption note:* On local PostgreSQL where `anon`, `authenticated`, and `service_role` do not exist, the `EXISTS (SELECT 1 FROM pg_roles WHERE rolname = target_role)` guard skips those role-specific grants/revokes cleanly while still executing `PUBLIC` revocations, `ENABLE ROW LEVEL SECURITY`, and `audit_events` triggers. Also note `pg_default_acl` entries owned by `supabase_admin` are outside `postgres`'s non-superuser authority and are not mutated; MatriX migrations execute as `postgres`, so `FOR ROLE current_user` governs all MatriX-created tables.

---

## 2. Row-Level Security (RLS) Coverage

- **Tables Covered (`18` total):** All `17` MatriX application tables listed above + `public.alembic_version` (guarded via `to_regclass`).
- **Policy Strategy:** `ALTER TABLE public.<table> ENABLE ROW LEVEL SECURITY` with **zero permissive policies** for `anon`, `authenticated`, or any PostgREST client role (deny-by-default).
- **`FORCE ROW LEVEL SECURITY` Intentionally Excluded:** MatriX uses custom FastAPI authentication (`PyJWT` + `Argon2id`) rather than Supabase Auth (`auth.uid()`), connecting through `postgres` (table owner with `rolbypassrls = true`). Leaving `FORCE ROW LEVEL SECURITY` disabled preserves FastAPI/SQLAlchemy/Alembic reads and writes with zero artificial Supabase Auth dependency.

---

## 3. `audit_events` Database-Level Immutability Implementation

1. **Privilege Revocation:** `PUBLIC`, `anon`, `authenticated`, and `service_role` lose all privileges on `public.audit_events`.
2. **Database Triggers & Function:**
   - Function: `public.prevent_audit_events_mutation()` (`RAISE EXCEPTION 'audit_events is append-only: % operations are prohibited', TG_OP`).
   - Trigger `trg_audit_events_prevent_update_delete`: `BEFORE UPDATE OR DELETE ON public.audit_events FOR EACH ROW`.
   - Trigger `trg_audit_events_prevent_truncate`: `BEFORE TRUNCATE ON public.audit_events FOR EACH STATEMENT`.
   - Blocks mutations even from table owner (`postgres`), `service_role`, or raw SQL sessions alongside existing ORM `before_update`/`before_delete` hooks.

---

## 4. Mandatory Runtime-Role & Data-Path Assessment

| Question | Assessment & Recommendation |
|---|---|
| **Should FastAPI continue using `postgres`?** | **Yes for current development/staging phase.** `postgres` owns the schema, executes Alembic migrations, and has `rolbypassrls = true`, matching the single-`DATABASE_URL` design established in P0/P1. |
| **Should a dedicated least-privilege runtime role be introduced?** | **Not inside Migration `0009`**, because separating runtime vs. migration roles requires provisioning an additional DB credential, updating deployment env configuration (`DATABASE_URL` vs. `MIGRATION_DATABASE_URL`), and updating tests/scripts. Recommended as a **dedicated pre-production ADR/hardening task**. |
| **Can migration ownership & runtime permissions be separated cleanly?** | **Yes, in a future task.** A `matrix_migrator` role would own DDL/migrations (`0001`–`0009`+), while a `matrix_runtime` role (`NOBYPASSRLS` or explicit `BYPASSRLS` + `NOINHERIT` + `NOSUPERUSER`) receives `SELECT, INSERT, UPDATE, DELETE` on application tables, `SELECT, INSERT` only on `audit_events` (eliminating `postgres` ownership privileges at runtime), and permissive RLS policies (`TO matrix_runtime USING (true) WITH CHECK (true)`) if `NOBYPASSRLS`. |
| **Does the RLS + REVOKE strategy block all Supabase Data API access paths?** | **Yes for `anon`, `authenticated`, and `service_role` on `public`:**<br>- `anon` & `authenticated` (`rolbypassrls = false`): blocked doubly by `REVOKE ALL` (PostgREST & `pg_graphql` permission check + schema hiding) **and** RLS with zero policies.<br>- `service_role` (`rolbypassrls = true`): RLS alone does **not** stop `service_role`, so explicit `REVOKE ALL ON TABLE/SEQUENCE/FUNCTION FROM service_role` + `ALTER DEFAULT PRIVILEGES` is what closes `service_role` table access in PostgREST/`pg_graphql`.<br>- Separate Supabase schemas (`auth`, `storage`, `realtime`) remain unaffected. |
| **Could the `audit_events` trigger interfere with legitimate foreign-key operations?** | **Evaluated against all backend `.delete()` paths & FKs:** Verified in `backend/` that MatriX uses soft deactivation (`is_active=False`, `status='suspended'/'archived'`) for `users` and `organizations` and only executes ORM `.delete()` on `custom_field_values`. However, `20261209_0002` declares `ON DELETE SET NULL` on `audit_events.actor_user_id` (`users.id`) and `audit_events.organization_id` (`organizations.id`). An unconditional `BEFORE UPDATE` trigger will **intentionally reject** a raw SQL `DELETE FROM users` or `DELETE FROM organizations` when referenced by `audit_events` rows (raising `audit_events is append-only: UPDATE operations are prohibited`). Any future GDPR hard-deletion of `users`/`organizations` must go through an approved anonymization procedure rather than allowing unrestricted `UPDATE` on `audit_events`. |

---

## 5. Upgrade & Downgrade Verification Behavior

- **Upgrade (`20261210_0008` → `20261210_0009`):** Offline SQL verified cleanly (`534` total lines from `<base>` → `20261210_0009`, zero `;;` double-semicolon artifacts). Sets default ACLs, revokes `PUBLIC`/`anon`/`authenticated`/`service_role` across all 17 MatriX tables + `alembic_version` + sequences + functions, enables RLS on all 17 tables + `alembic_version`, creates `prevent_audit_events_mutation()`, attaches both triggers, and revokes execute privileges on the trigger function.
- **Downgrade (`20261210_0009` → `20261210_0008`):** Offline SQL verified cleanly (`184` total lines `20261210_0009` → `base`, zero `DROP TABLE` / `TRUNCATE` data operations). Drops both triggers and trigger function, disables RLS on all 17 tables + `alembic_version`, and restores pre-`0009` `anon`/`authenticated`/`service_role` table/sequence/function grants and default privileges without dropping any application data.

---

## 6. Test Evidence

*Note: All tests below verify syntax, chain linkage, offline PostgreSQL DDL generation, and isolated SQLite regression. **Live PostgreSQL execution of `0009` has NOT been executed yet.***

| Check / Suite | Command | Result | Passed | Failed | Skipped |
|---|---|---|---:|---:|---:|
| Migration `0009` chain + offline SQL assertions (`test_migration_0009_chain_and_offline_postgresql_sql`) | `pytest tests -v -ra` | **PASS** (offline SQL + metadata parity) | 1 | 0 | 0 |
| Full Backend Unit & API Suite (14 files) | `Set-Location apps\api; .\.venv\Scripts\pytest.exe tests -v -ra` | **PASS** (exit `0`, SQLite + offline checks) | 81 | 0 | 0 |
| Cross-Surface Integration Suite (`test_api_web_contract.py`) | `.\apps\api\.venv\Scripts\pytest.exe tests\integration -v -ra` | **PASS** (exit `0`) | 2 | 0 | 0 |
| Alembic `heads`, `history`, `upgrade head --sql` (`534` lines), `downgrade 20261210_0009:base --sql` (`184` lines) | `alembic ... --sql` | **PASS** (exit `0`, head=`20261210_0009`) | 4 | 0 | 0 |
| Live PostgreSQL Execution (`upgrade` / `downgrade` / PostgREST probe) | — | **NOT VERIFIED / NOT RUN** (explicitly unauthorized in this phase) | 0 | 0 | 0 |

---

## 7. Remaining Risks & Pre-Production Recommendations

1. **Live Execution Pending Approval:** Actual PostgreSQL syntax execution (`DO $$ ... $$`, `pg_roles` guards, `pgrst_ddl_watch` interaction, trigger blocking behavior) will be verified only during the authorized `alembic upgrade head` + post-migration read/negative checks.
2. **Future Runtime Role Separation:** Plan a separate pre-production ADR/task to split migration ownership (`postgres`/`matrix_migrator`) from a non-owner least-privilege runtime role (`matrix_runtime`).
3. **GDPR User/Org Deletion Interaction:** Hard SQL `DELETE FROM users` or `DELETE FROM organizations` with existing `audit_events` references is intentionally blocked by `trg_audit_events_prevent_update_delete`.
4. **Supabase Dashboard Hygiene:** Keep `service_role` keys out of all client environments and confirm PostgREST `public` table endpoints disappear/return permission errors after `alembic upgrade head`.
