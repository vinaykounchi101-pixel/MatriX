# MatriX — Migration 0009 Final Security Impact Review

**Review Date:** 2026-12-10  
**Target Baseline Inspected:** GitHub `main` @ `7fee2df4d5c05db3fe1230e5cc2e024502c3fa7e` (clean working tree before report creation)  
**Primary Migration Reviewed:** [`backend/migrations/versions/20261210_0009_supabase_security_lockdown.py`](file:///e:/Projects/MatriX/backend/migrations/versions/20261210_0009_supabase_security_lockdown.py)  
**Target Report Path:** [`docs/reports/MATRIX_MIGRATION_0009_FINAL_SECURITY_IMPACT_REVIEW.md`](file:///e:/Projects/MatriX/docs/reports/MATRIX_MIGRATION_0009_FINAL_SECURITY_IMPACT_REVIEW.md)

---

## 1. Executive Verdict: **CONDITIONAL GO**

Migration `20261210_0009_supabase_security_lockdown.py` is **safe to execute against the empty MatriX development/staging Supabase database** (`0` public tables) with **no blocking Critical or High defects**. Live read-only catalog inspection proves that all Supabase-managed product schemas (`auth`, `storage`, `realtime`, `graphql`, `graphql_public`, `vault`, `pgbouncer`) are owned by dedicated platform/admin roles (`supabase_admin`, `supabase_auth_admin`, `supabase_storage_admin`, `supabase_realtime_admin`), **not** `postgres`—so `ALTER DEFAULT PRIVILEGES FOR ROLE postgres ...` will **not** break Auth, Storage, Realtime, GraphQL, or PostgREST.

However, live catalog evidence also establishes **one verified `postgres`-owned platform schema (`extensions`)** and **two operational conditions** that justify **CONDITIONAL GO** (safe for dev/staging initial migration after live post-migration verification; address operational conditions before installing future extensions, supporting GDPR user/org hard-deletes, or deploying production):

1. **Future `extensions` Functions Created by `postgres` (`FIND-IMP-01`, MEDIUM):** Schema `extensions`, extensions `pgcrypto`/`uuid-ossp`/`pg_stat_statements`, and `49` existing functions in `extensions` **are owned by `postgres`**. Global `ALTER DEFAULT PRIVILEGES FOR ROLE postgres REVOKE EXECUTE ON FUNCTIONS FROM PUBLIC` will strip `PUBLIC EXECUTE` on **future** functions/extensions installed into `extensions` by `postgres` (though existing `49` functions remain unaffected).
2. **`audit_events` Trigger vs. `ON DELETE SET NULL` FKs (`FIND-IMP-02`, MEDIUM):** `trg_audit_events_prevent_update_delete` intentionally blocks raw SQL `DELETE FROM users` or `DELETE FROM organizations` referenced by `audit_events` rows because `20261209_0002` declares `ON DELETE SET NULL`. Safe for current soft-deactivation flows; must be handled before any hard-deletion/GDPR erasure workflow.
3. **Runtime `postgres` Role Has `BYPASSRLS` (`FIND-IMP-03`, MEDIUM):** FastAPI uses `postgres` (`BYPASSRLS`, `CREATEROLE`, `CREATEDB`, `pg_read_all_data`). RLS locks out `anon`/`authenticated` and `REVOKE ALL` locks out `service_role`, but RLS provides **no** tenant boundary against bugs inside FastAPI; separate `matrix_migrator` and `matrix_runtime` before production.

---

## 2. Verified Facts vs. Assumptions

| Category | Verified Fact (Observed Directly in Repo or Live Read-Only Supabase Catalog) |
|---|---|
| **Git `main` State** | `HEAD` and `origin/main` both equal `7fee2df4d5c05db3fe1230e5cc2e024502c3fa7e`; working tree clean prior to creating this report. |
| **Schema Ownership (Live Supabase)** | `auth`, `graphql`, `graphql_public`, `realtime`, `storage`, `vault`, `pg_catalog`, `information_schema` → `supabase_admin`; `pgbouncer` → `pgbouncer`; `public` → `pg_database_owner`; **`extensions` → `postgres`**. |
| **Function Ownership (Live Supabase)** | Non-system functions (`pg_proc`): `auth` (`4`, `supabase_auth_admin`), `storage` (`24`, `supabase_storage_admin`), `realtime` (`19`, `supabase_realtime_admin`), `graphql_public` (`1`, `supabase_admin`), `pgbouncer` (`1`, `supabase_admin`), `vault` (`5`, `supabase_admin`), **`extensions` (`49` `postgres` + `6` `supabase_admin`)**, `public` (`0`). |
| **Extension Ownership (Live Supabase)** | `pgcrypto`, `uuid-ossp`, `pg_stat_statements` are in schema `extensions` owned by **`postgres`**; `plpgsql` (`pg_catalog`) and `supabase_vault` (`vault`) are owned by `supabase_admin`. |
| **Default ACLs (`pg_default_acl`)** | `postgres` currently has explicit `pg_default_acl` entries **only** in `public` (`r`/`S`/`f` → `{postgres,anon,authenticated,service_role}`) and `storage` (`r`/`S`/`f` → `{postgres,anon,authenticated,service_role}`), and **zero global (`defaclnamespace = 0`) entries**. |
| **Unverified Until Execution** | Actual PostgreSQL 17 execution of `0001`–`0009`, runtime `pgrst_ddl_watch` reload behavior, live `role_table_grants` post-migration, and live `audit_events` trigger rejection (offline SQL generation only has been executed so far). |

---

## 3. Global Function Privilege Impact Analysis

Evaluating the exact statement in [`20261210_0009`](file:///e:/Projects/MatriX/backend/migrations/versions/20261210_0009_supabase_security_lockdown.py#L64):

```sql
ALTER DEFAULT PRIVILEGES FOR ROLE postgres REVOKE EXECUTE ON FUNCTIONS FROM PUBLIC
```

1. **Does it affect existing Supabase platform functions or extensions?**
   - **No.** `ALTER DEFAULT PRIVILEGES` in PostgreSQL applies strictly to **future objects** created after the statement executes. All existing `49` `postgres`-owned functions in `extensions`, as well as all `auth`, `storage`, `realtime`, `graphql_public`, `vault`, and `pgbouncer` functions, keep their current `pg_proc.proacl`.
2. **Can it affect Supabase-managed schemas (`auth`, `storage`, `realtime`, `graphql`, `vault`) subsequently?**
   - **No.** Functions and tables in `auth`, `storage`, `realtime`, `graphql`, and `vault` are created and owned by `supabase_auth_admin`, `supabase_storage_admin`, `supabase_realtime_admin`, and `supabase_admin`—not `postgres`. Even though `postgres` has legacy `pg_default_acl` entries on `storage`, `supabase_storage_admin` owns storage migrations (`storage` functions are owned by `supabase_storage_admin`).
3. **Can it affect `extensions` or other custom schemas subsequently?**
   - **Yes (for future `postgres`-created objects only).** Schema `extensions` is owned by `postgres`. If a future migration or Supabase Dashboard action enables a new extension in `extensions` (such as `pg_trgm` for Slice 5 search, `unaccent`, `citext`, or `vector`) as `postgres`, its newly created functions will **not** receive `PUBLIC EXECUTE` automatically.
   - `postgres` itself (as owner) and superusers can still execute them, **but** any future non-owner role (such as `dashboard_user`, `anon`, `authenticated`, `service_role`, or a future least-privilege `matrix_runtime` role) would hit `permission denied for function ...` unless explicitly granted `EXECUTE` (or covered by a per-schema `IN SCHEMA extensions` default rule).
4. **Is the global statement necessary for `public`-schema lockdown, or does a narrower safe design exist?**
   - **Technically necessary under PostgreSQL's `ALTER DEFAULT PRIVILEGES` merge semantics:** In PostgreSQL, `acldefault(OBJECT_FUNCTION, owner)` hardwires `PUBLIC EXECUTE` globally when no `defaclnamespace = 0` override exists, and schema-specific `ALTER DEFAULT PRIVILEGES ... IN SCHEMA public REVOKE ALL ON FUNCTIONS FROM PUBLIC` is **additive/merged** on top of global defaults—it **cannot** override a missing global revocation (`=X`). Without the global `REVOKE EXECUTE ON FUNCTIONS FROM PUBLIC`, any future function created in `public` by `postgres` would automatically grant `EXECUTE` to `PUBLIC` (inherited by `anon` and `authenticated`).
   - **Narrower alternative trade-off:** The only way to avoid touching global `PUBLIC EXECUTE` would be keeping global defaults unchanged and relying purely on explicit per-function `REVOKE ALL ON FUNCTION ... FROM PUBLIC` inside every future migration (or adding an additive `ALTER DEFAULT PRIVILEGES FOR ROLE postgres IN SCHEMA extensions GRANT EXECUTE ON FUNCTIONS TO PUBLIC` if/when non-`postgres` roles call new `extensions` functions). Keeping the global `REVOKE` in `0009` is therefore **justified for defense-in-depth**, with explicit awareness of the `extensions` side-effect.

---

## 4. Upgrade and Downgrade Symmetry Assessment

| Target Scope | Pre-Migration Verified State | `0009` Upgrade (`0008` → `0009`) | `0009` Downgrade (`0009` → `0008`) | Assessment |
|---|---|---|---|---|
| **Global Function Defaults (`defaclnamespace = 0`, `current_user`)** | 0 rows (`PUBLIC EXECUTE` active via `acldefault`) | `REVOKE EXECUTE ON FUNCTIONS FROM PUBLIC` | `GRANT EXECUTE ON FUNCTIONS TO PUBLIC` | **Symmetric** |
| **`public` Default ACLs (`r`, `S`, `f`, `current_user`)** | `{postgres, anon, authenticated, service_role}` (no `PUBLIC` entries) | Revokes `PUBLIC`, `anon`, `authenticated`, `service_role` | Restores `GRANT ALL` for `anon`, `authenticated`, `service_role` only (does not grant `PUBLIC`) | **Symmetric** |
| **17 MatriX Tables + `alembic_version`** | RLS off; `anon`/`authenticated`/`service_role` hold `ALL`; no `PUBLIC` grants | Revokes `PUBLIC` + API roles; enables RLS (zero permissive policies) | Drops triggers/fn; disables RLS; restores `anon`/`authenticated`/`service_role` `ALL` grants; zero rows dropped | **Symmetric (data preserved)** |
| **Existing `public` Sequences/Functions** | `0` sequences, `0` functions | `REVOKE ALL ON ALL SEQUENCES/FUNCTIONS IN SCHEMA public` + trigger fn locked | Drops `0009` trigger fn; `GRANT ALL ON ALL SEQUENCES/FUNCTIONS` to API roles | **Symmetric for `0001`–`0008`; see `FIND-IMP-04` below** |

---

## 5. Audit Trigger & Foreign-Key Compatibility

- **Trigger Coverage:** `trg_audit_events_prevent_update_delete` (`BEFORE UPDATE OR DELETE FOR EACH ROW`) + `trg_audit_events_prevent_truncate` (`BEFORE TRUNCATE FOR EACH STATEMENT`) on `public.audit_events`.
- **Foreign-Key Inventory (`20261209_0001`–`20261210_0008`):**
  - `audit_events.actor_user_id` → `users.id` (`ON DELETE SET NULL`) and `audit_events.organization_id` → `organizations.id` (`ON DELETE SET NULL`).
  - CRM composite FKs (`accounts`, `contacts`, `leads`, `opportunities`) all use `ON DELETE NO ACTION` or `ON DELETE RESTRICT` (`0006`/`0008`); child join/history FKs (`account_contacts`, `team_memberships`, `custom_field_values`) cascade only on their own tables, not `audit_events`.
- **Compatibility Finding:** All implemented application operations (user/org status changes, lead/account/contact/opportunity/pipeline archival, `refresh_tokens` revocation, `custom_field_values` deletion) only `INSERT` into `audit_events` and never trigger `UPDATE`/`DELETE` on `audit_events`. Only a raw SQL `DELETE FROM users` or `DELETE FROM organizations` referenced by an audit event would trigger `ON DELETE SET NULL` and be **blocked** by `trg_audit_events_prevent_update_delete`.

---

## 6. Runtime Database-Role Limitations (`postgres` with `BYPASSRLS`)

- Observed `postgres` privileges: `rolbypassrls = true`, `rolcreaterole = true`, `rolcreatedb = true`, member of `anon`, `authenticated`, `authenticator`, `service_role`, `pg_read_all_data`, `supabase_privileged_role`.
- **Security Implication:** While `0009` closes Supabase Data API bypass paths (`anon`, `authenticated`, `service_role`), FastAPI itself connects as `postgres` and **bypasses RLS** across all tenants. Tenant isolation inside FastAPI therefore relies entirely on `TenantGuard`, service authorization, and composite `(organization_id, id)` FKs. `trg_audit_events_prevent_update_delete` still prevents accidental `UPDATE`/`DELETE` on `audit_events` even as `postgres`, though `postgres` retains privilege to drop the trigger if compromised.

---

## 7. Prioritized Findings Register

| Finding ID | Severity | Description & Evidence | Recommended Action |
|---|---|---|---|
| **FIND-IMP-01** | **MEDIUM** | Global `ALTER DEFAULT PRIVILEGES FOR ROLE postgres REVOKE EXECUTE ON FUNCTIONS FROM PUBLIC` also affects future `postgres`-created functions/extensions in schema `extensions` (where `postgres` owns schema + `49` functions from `pgcrypto`/`uuid-ossp`/`pg_stat_statements`). | Document in ops runbook; when adding future extensions in `extensions` called by non-`postgres` roles (or introducing `matrix_runtime`), either grant explicit `EXECUTE` or add additive `ALTER DEFAULT PRIVILEGES FOR ROLE postgres IN SCHEMA extensions GRANT EXECUTE ON FUNCTIONS TO <role>` (not needed before initial dev/staging migration). |
| **FIND-IMP-02** | **MEDIUM** | `trg_audit_events_prevent_update_delete` blocks `ON DELETE SET NULL` cascading updates on `audit_events` if `users` or `organizations` rows are ever hard-deleted in SQL (`20261209_0002#L190-L201`). | Keep user/org lifecycle soft-deactivated (`is_active=False`, `status='suspended'`); design a future controlled GDPR anonymization procedure before supporting hard user/org deletion. |
| **FIND-IMP-03** | **MEDIUM** | FastAPI runtime connects as `postgres` (`BYPASSRLS`, `pg_read_all_data`, `CREATEROLE`), so compromise or unguarded FastAPI SQL bypasses RLS. | Authorize a pre-production ADR/task separating `matrix_migrator` (DDL owner) from a non-owner least-privilege `matrix_runtime` role. |
| **FIND-IMP-04** | **LOW** | `REVOKE/GRANT ALL ON ALL SEQUENCES/FUNCTIONS IN SCHEMA public` in `0009` assumes future `public` sequences/functions are owned by `current_user` (`postgres`) and not by `supabase_admin` (`public` currently has `0` sequences and `0` functions). Also, manual custom per-object grants applied before `0009` cannot be reconstructed statically on downgrade. | Snapshot `pg_default_acl` and `relacl` prior to any future pre-production migration changes; keep `public` reserved for `postgres`-owned MatriX objects. |

---

## 8. Recommended Pre-Execution & Post-Migration Checks (No Code Changes Required for Dev/Staging)

1. **No changes to `20261210_0009` are required before dev/staging execution** (all existing tests `81 passed` + `2 integration passed`, offline SQL clean).
2. **Immediately after authorized `alembic upgrade head`, verify live on Supabase (read-only):**
   - `alembic current` == `20261210_0009 (head)` and `18` tables in `public` (`17` CRM/auth + `alembic_version`) all report `pg_tables.rowsecurity = true`.
   - `information_schema.role_table_grants` shows **zero** rows in `public` for `PUBLIC`, `anon`, `authenticated`, and `service_role`.
   - `pg_default_acl` shows `{postgres=X/postgres}` globally (`defaclnamespace = 0`, `objtype = 'f'`) and only `postgres` grants in `public`.
   - Negative check: `trg_audit_events_prevent_update_delete` and `trg_audit_events_prevent_truncate` exist on `public.audit_events`.
   - FastAPI `GET /api/v1/health` (`200 OK`) and `GET /api/v1/ready` (`200 OK`).

---

## 9. Compliance & Integrity Confirmation

- **Read-Only Execution:** Zero database writes, migrations, `GRANT`/`REVOKE` statements, or schema modifications were executed. Supabase remains empty (`0` public tables).
- **Source & Git Integrity:** Zero source files, migrations, tests, configs, or existing docs were modified; no `.env` or secret values were accessed or exposed; no Git commit or push occurred.
