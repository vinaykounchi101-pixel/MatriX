# MatriX — Migration 0009 Security Design Review (`20261210_0009_supabase_security_lockdown.py`)

**Review Date:** 2026-12-10 (Updated after PostgreSQL Security Review Corrections: Finding 1 & Finding 2)  
**Migration File:** [`backend/migrations/versions/20261210_0009_supabase_security_lockdown.py`](file:///e:/Projects/MatriX/backend/migrations/versions/20261210_0009_supabase_security_lockdown.py)  
**Parent Revision:** `20261210_0008`  
**Target Report Path:** [`docs/reports/MATRIX_MIGRATION_0009_SECURITY_DESIGN_REVIEW.md`](file:///e:/Projects/MatriX/docs/reports/MATRIX_MIGRATION_0009_SECURITY_DESIGN_REVIEW.md)

---

## Final Status: **READY FOR FINAL SECURITY REVIEW**

**Execution & Git Safety Confirmation:** **No migrations, `GRANT`/`REVOKE` statements, or database writes were executed against Supabase.** Revisions `20261209_0001` through `20261210_0008` were not modified. No `.env` file was accessed. No Git commit or push occurred.

---

## 1. Security Review Corrections Applied (Finding 1 & Finding 2)

### 1.1 Finding 1 — Global vs. Per-Schema Default Function Privileges

#### Pre-Migration `pg_default_acl` Observation (`MATRIX_SUPABASE_SECURITY_PREFLIGHT.md`)
- **Global (`defaclnamespace = 0`) for `postgres`:** **Zero rows** in `pg_default_acl`. In PostgreSQL's hardwired `acldefault(OBJECT_FUNCTION, owner)`, functions grant `EXECUTE` (`=X`) to `PUBLIC` by default when no global override exists.
- **Per-schema (`defaclnamespace = 'public'`) for `postgres`:** `{postgres=X/postgres, anon=X/postgres, authenticated=X/postgres, service_role=X/postgres}` for `objtype = 'f'` (alongside `arwdDxtm` on tables `r` and `rwU` on sequences `S`).

#### Difference Between Global and Schema-Specific Default Privileges
- `ALTER DEFAULT PRIVILEGES FOR ROLE <role> IN SCHEMA public REVOKE ALL ON FUNCTIONS FROM PUBLIC` sets a per-schema entry (`defaclnamespace = 'public'`) only. It **does not** remove PostgreSQL's global hardwired `PUBLIC EXECUTE` default (`defaclnamespace = 0`), meaning functions created in other schemas owned by `<role>`—or ACL evaluations where global defaults merge with schema rules—can still inherit `PUBLIC EXECUTE`.
- `ALTER DEFAULT PRIVILEGES FOR ROLE <role> REVOKE EXECUTE ON FUNCTIONS FROM PUBLIC` (without `IN SCHEMA`) writes the global (`defaclnamespace = 0`) `pg_default_acl` override `{postgres=X/postgres}`, removing `PUBLIC EXECUTE` globally for functions created by `<role>`.

#### Correction Implemented in `_lockdown_postgresql()`
1. **Global function default revocation:** Executes `ALTER DEFAULT PRIVILEGES FOR ROLE <current_user> REVOKE EXECUTE ON FUNCTIONS FROM PUBLIC`.
2. **Schema-specific default revocations retained:** Executes `ALTER DEFAULT PRIVILEGES FOR ROLE <current_user> IN SCHEMA public REVOKE ALL ON TABLES / SEQUENCES / FUNCTIONS` for `PUBLIC`, `anon`, `authenticated`, and `service_role` (guarded by `pg_roles`).
3. **Existing objects & trigger function revocation:** Revokes `ALL` on all 17 MatriX tables, `public.alembic_version`, `ALL SEQUENCES IN SCHEMA public`, `ALL FUNCTIONS IN SCHEMA public`, and explicitly `public.prevent_audit_events_mutation()` from `PUBLIC`, `anon`, `authenticated`, and `service_role`.

### 1.2 Finding 2 — Downgrade Privilege Restoration & Non-Broadening Analysis

#### Pre-Migration vs. Post-Downgrade State Comparison

| ACL Scope | Verified Pre-Migration State | `0009` Upgrade State | `0009` Downgrade State | Exact Match? |
|---|---|---|---|---|
| **Global Function Defaults (`defaclnamespace = 0`, `current_user`)** | 0 rows (`acldefault` gives `=X` `PUBLIC EXECUTE`) | `{<owner>=X/<owner>}` (`PUBLIC` removed) | `ALTER DEFAULT PRIVILEGES FOR ROLE <current_user> GRANT EXECUTE ON FUNCTIONS TO PUBLIC` (restores global `PUBLIC` default) | **Yes** |
| **`public` Schema Defaults (`r`, `S`, `f` for `current_user`)** | `postgres` + `anon`, `authenticated`, `service_role` (`arwdDxtm` / `rwU` / `X`); no `PUBLIC` entry in `pg_default_acl` rows | `PUBLIC`, `anon`, `authenticated`, `service_role` revoked | `GRANT ALL ON TABLES / SEQUENCES / FUNCTIONS TO anon, authenticated, service_role` (does **not** add `PUBLIC` grants to `public` defaults) | **Yes** |
| **17 MatriX Tables + `alembic_version`** | Owned by `postgres`; `anon`, `authenticated`, `service_role` hold `ALL` (`arwdDxtm`); no `PUBLIC` table grants; RLS disabled | `PUBLIC`, `anon`, `authenticated`, `service_role` revoked; RLS enabled (deny-by-default) | Triggers/function dropped, RLS disabled, `GRANT ALL` restored to `anon`, `authenticated`, `service_role` (no `PUBLIC` table grants; zero data dropped) | **Yes** |
| **Sequences & Functions in `public`** | `0` sequences and `0` functions in pre-migration `public` | All revoked from `PUBLIC` + API roles; `prevent_audit_events_mutation()` added & locked | `prevent_audit_events_mutation()` dropped; `GRANT ALL` on `ALL SEQUENCES/FUNCTIONS IN SCHEMA public` restored for `anon`, `authenticated`, `service_role` | **Yes for `0001`–`0008` baseline** |

#### ACL States That Cannot Be Reconstructed Losslessly & Safe Alternative
- **Custom manual grants/revocations outside default ACLs:** If an administrator manually applied non-default per-object grants or revocations *after* `0008` and *before* `0009` (for example, granting `PUBLIC EXECUTE` on one custom function while revoking it on another, or modifying grants on an admin-created function), static SQL in `downgrade()` cannot reconstruct arbitrary prior per-object ACLs without broadening or narrowing them. Likewise, `pg_default_acl` entries owned by `supabase_admin` are outside non-superuser `postgres` authority.
- **Safe Alternative:** For environments with custom manual ACLs, take a read-only DDL/ACL snapshot prior to upgrade (`pg_dump --schema-only` or querying `pg_class.relacl` / `pg_proc.proacl` / `pg_default_acl`) and prefer rolling forward with targeted `GRANT` migrations rather than relying on blanket `downgrade()` privilege restoration. (In `0009`, restoring `GLOBAL GRANT EXECUTE ON FUNCTIONS TO PUBLIC` and `public` schema grants strictly for `anon`/`authenticated`/`service_role` avoids granting `PUBLIC` privileges on tables or sequences.)

---

## 2. Exact Objects, RLS Coverage & `audit_events` Immutability

- **RLS Coverage (`18` tables):** `ALTER TABLE public.<tbl> ENABLE ROW LEVEL SECURITY` on all 17 MatriX tables (`users`, `organizations`, `organization_memberships`, `refresh_tokens`, `audit_events`, `teams`, `team_memberships`, `accounts`, `contacts`, `account_contacts`, `leads`, `custom_field_definitions`, `custom_field_values`, `crm_duplicate_rules`, `pipelines`, `pipeline_stages`, `opportunities`) plus `public.alembic_version` (when present). Zero permissive policies for `anon`/`authenticated`; `FORCE ROW LEVEL SECURITY` omitted so FastAPI (`postgres` owner + `BYPASSRLS`) continues operating without Supabase Auth.
- **`audit_events` Protection:** `public.prevent_audit_events_mutation()` attached via `BEFORE UPDATE OR DELETE` (`FOR EACH ROW`) and `BEFORE TRUNCATE` (`FOR EACH STATEMENT`), blocking mutations even from table owner or `service_role` (with intentional rejection of raw SQL `DELETE FROM users`/`organizations` that would trigger `ON DELETE SET NULL` updates on `audit_events`).

---

## 3. Mandatory Runtime-Role Assessment Summary

- **Continue `postgres` for dev/staging:** Recommended now so migrations, table ownership, and `BYPASSRLS` match single-`DATABASE_URL` operation.
- **Separate `matrix_migrator` + `matrix_runtime`:** Recommended as a dedicated pre-production ADR/hardening task rather than modifying runtime credential architecture inside `0009`.

---

## 4. Test Evidence & Explicit Limitations

| Check / Suite | Command | Result | Passed | Failed | Skipped |
|---|---|---|---:|---:|---:|
| Migration `0009` chain + global/schema ACL + downgrade offline SQL tests (`test_migration_0009_chain_and_offline_postgresql_sql`) | `pytest tests -v -ra` | **PASS** (offline SQL assertions + `base:head` & `0009:base`) | 1 | 0 | 0 |
| Full Backend Unit & API Suite (14 files) | `Set-Location apps\api; .\.venv\Scripts\pytest.exe tests -v -ra` | **PASS** (exit `0`, SQLite + offline checks) | 81 | 0 | 0 |
| Cross-Surface Integration Suite (`test_api_web_contract.py`) | `.\apps\api\.venv\Scripts\pytest.exe tests\integration -v -ra` | **PASS** (exit `0`) | 2 | 0 | 0 |
| Alembic CLI (`heads`, `history`, `upgrade head --sql` `535` lines, `downgrade 20261210_0009:base --sql` `185` lines) | `alembic ...` | **PASS** (exit `0`, head=`20261210_0009`) | 4 | 0 | 0 |
| Live PostgreSQL ACL / `CREATE FUNCTION` / Trigger Execution | — | **NOT VERIFIED / NOT RUN** (strictly forbidden in this phase) | 0 | 0 | 0 |

### Explicit Verification Limitations
- **Offline SQL generation and text assertions do not prove live PostgreSQL catalog/ACL behavior.** Actual `pg_default_acl` (`defaclnamespace = 0` vs `public`), `CREATE FUNCTION` inheritance under `postgres`, `pg_roles` checks, and `audit_events` trigger execution on PostgreSQL 17.12 can only be verified during an authorized PostgreSQL execution/smoke test phase.
