# MatriX — Supabase PostgreSQL Security Preflight Report

**Audit Date:** 2026-12-10  
**Scope:** Strictly read-only database privilege, default-ACL, PostgREST exposure, RLS, and `audit_events` security preflight prior to initial migration (`20261209_0001` → `20261210_0008`)  
**Target Report Path:** [`docs/reports/MATRIX_SUPABASE_SECURITY_PREFLIGHT.md`](file:///e:/Projects/MatriX/docs/reports/MATRIX_SUPABASE_SECURITY_PREFLIGHT.md)

---

## Executive Verdict: **SAFE TO MIGRATE AFTER SPECIFIED CONTROLS**

On the live target Supabase PostgreSQL instance, **PostgreSQL `pg_default_acl` currently grants full table privileges (`arwdDxtm` — `INSERT`, `SELECT`, `UPDATE`, `DELETE`, `TRUNCATE`, `REFERENCES`, `TRIGGER`, `MAINTAIN`) to `anon`, `authenticated`, and `service_role` on every new table created by `postgres` in the `public` schema**, and Supabase's PostgREST schema-reload event triggers (`pgrst_ddl_watch`, `issue_pg_graphql_access`) are enabled.

Because MatriX migrations `20261209_0001` through `20261210_0008` **do not** enable Row-Level Security (RLS) and **do not** revoke `anon`/`authenticated` privileges, executing them alone would immediately expose all 17 MatriX tables (`users`, `refresh_tokens`, `organizations`, `audit_events`, `leads`, `accounts`, `contacts`, `opportunities`, etc.) through Supabase's PostgREST/GraphQL APIs without passing through FastAPI authentication, RBAC, or tenant isolation.

Adding and applying the specified controls (**revoking `anon`/`authenticated`/`PUBLIC` privileges + `ALTER DEFAULT PRIVILEGES` + enabling deny-by-default RLS on all `public` tables + adding DB-level `audit_events` protection**) makes migration safe while preserving 100% compatibility with MatriX's custom FastAPI authentication.

---

## 1. Observed Supabase Roles, Schema ACLs & Default Privileges

All metadata below was queried read-only from live Supabase PostgreSQL (`17.12`) without modifying roles, ACLs, policies, schemas, or `.env` files.

### 1.1 Role Capabilities & Memberships (`pg_roles`, `pg_auth_members`)

| Role | Can Login | Superuser | `BYPASSRLS` | `CREATEROLE` | `CREATEDB` | Observed Role Members / Purpose |
|---|---|---|---|---|---|---|
| **`postgres`** *(App DB Role)* | Yes | No | **Yes** | Yes | Yes | Current MatriX connection user (`session_user == current_user`). Member of `anon`, `authenticated`, `authenticator`, `service_role`, `pg_read_all_data`, `supabase_privileged_role`. |
| **`authenticator`** | Yes | No | No | No | No | Supabase PostgREST login role; switches via `SET ROLE` to `anon`, `authenticated`, `service_role`. |
| **`anon`** | No | No | **No** | No | No | Unauthenticated Supabase Data API role (`authenticator` is member). |
| **`authenticated`** | No | No | **No** | No | No | Authenticated Supabase Auth Data API role (`authenticator` is member; unused by MatriX custom auth). |
| **`service_role`** | No | No | **Yes** | No | No | Elevated Supabase Data API role (`authenticator` is member; key must never be exposed). |
| **`supabase_admin`** | Yes | **Yes** | **Yes** | Yes | Yes | Managed Supabase platform superuser. |

### 1.2 `public` Schema Privileges (`pg_namespace`)

- **Owner:** `pg_database_owner`
- **Observed `nspacl`:** `{pg_database_owner=UC/pg_database_owner,=U/pg_database_owner,postgres=U/pg_database_owner,anon=U/pg_database_owner,authenticated=U/pg_database_owner,service_role=U/pg_database_owner}`

| Principal | `USAGE` on `public` | `CREATE` on `public` |
|---|---|---|
| `PUBLIC` | **Yes (`true`)** | No |
| `anon` | **Yes (`true`)** | No |
| `authenticated` | **Yes (`true`)** | No |
| `service_role` | **Yes (`true`)** | No |
| `postgres` (App DB Role) | **Yes (`true`)** | **Yes (`true`)** |

### 1.3 Default Privileges in `public` (`pg_default_acl`)

Observed `pg_default_acl` entries for schema `public`:

| Grantor | Object Type | Observed ACL | Effective Meaning for New Objects Created by Migrations |
|---|---|---|---|
| `postgres` | Tables (`r`) | `{postgres=arwdDxtm/postgres, anon=arwdDxtm/postgres, authenticated=arwdDxtm/postgres, service_role=arwdDxtm/postgres}` | Every table created by `postgres` automatically grants **all DML + truncate + trigger + reference privileges** to `anon`, `authenticated`, and `service_role`. |
| `postgres` | Sequences (`S`) | `{postgres=rwU/postgres, anon=rwU/postgres, authenticated=rwU/postgres, service_role=rwU/postgres}` | Full sequence read/update/usage granted to `anon`, `authenticated`, `service_role`. |
| `postgres` | Functions (`f`) | `{postgres=X/postgres, anon=X/postgres, authenticated=X/postgres, service_role=X/postgres}` | Execute granted to `anon`, `authenticated`, `service_role`. |
| `supabase_admin` | `r` / `S` / `f` | Same `arwdDxtm` / `rwU` / `X` grants to `postgres`, `anon`, `authenticated`, `service_role` | Same permissive defaults for admin-created objects. |

### 1.4 Enabled DDL Event Triggers (`pg_event_trigger`)
- `pgrst_ddl_watch` (`ddl_command_end`, enabled) & `pgrst_drop_watch` (`sql_drop`, enabled) — PostgREST schema cache updates automatically upon table creation.
- `issue_pg_graphql_access`, `issue_graphql_placeholder`, `issue_pg_cron_access`, `issue_pg_net_access` (enabled).

---

## 2. Bypass Exposure Analysis (Supabase Data API vs. MatriX FastAPI)

**Finding:** **YES — newly created `public` tables would be directly readable and writable via Supabase APIs (`PostgREST` / `pg_graphql`) without going through MatriX FastAPI.**

- When `alembic upgrade head` runs `20261209_0001`–`20261210_0008` as `postgres`:
  1. All 17 application tables (`users`, `refresh_tokens`, `organizations`, `organization_memberships`, `audit_events`, `teams`, `team_memberships`, `accounts`, `contacts`, `account_contacts`, `leads`, `custom_field_definitions`, `custom_field_values`, `crm_duplicate_rules`, `pipelines`, `pipeline_stages`, `opportunities`) plus `alembic_version` are created in `public`.
  2. `pg_default_acl` immediately grants `anon` and `authenticated` `SELECT, INSERT, UPDATE, DELETE, TRUNCATE` (`arwdDxtm`) on every table.
  3. `pgrst_ddl_watch` triggers PostgREST to publish those tables in `public`.
  4. Anyone possessing the Supabase project URL and `anon` key could read/modify/delete multi-tenant CRM data, `users.password_hash`, `refresh_tokens.token_hash`, and `audit_events` directly over HTTPS, completely bypassing FastAPI authentication, CSRF, RBAC, and `TenantGuard`.

---

## 3. Implications of Creating Tables Without Row-Level Security (RLS)

1. **Zero Database Isolation for `anon`/`authenticated`:** Because `anon` and `authenticated` hold `USAGE` on `public` and default `arwdDxtm` privileges on tables, tables created without `ENABLE ROW LEVEL SECURITY` permit unauthenticated (`anon`) and cross-tenant (`authenticated`) access to all rows and columns.
2. **Sensitive Auth & Audit Leakage:** Even in single-tenant testing, sensitive security columns (`users.password_hash`, `refresh_tokens.token_hash`, `audit_events.metadata_json`) have no column or row barrier at the Supabase Data API edge unless revoked and RLS-protected.
3. **Why RLS Alone Without `REVOKE` Is Incomplete (and Vice Versa):**
   - `ENABLE ROW LEVEL SECURITY` with **no permissive policies** immediately blocks `anon` and `authenticated` (since both have `rolbypassrls = false`), even if table grants exist (`0` rows returned/mutable).
   - `REVOKE ALL ... FROM anon, authenticated, PUBLIC` + `ALTER DEFAULT PRIVILEGES` stops table/sequence/function visibility at the permission-check layer itself (so PostgREST doesn't even see/expose table endpoints for `anon`/`authenticated`).
   - Combining **both** (`REVOKE` + default ACL cleanup + `ENABLE ROW LEVEL SECURITY` deny-by-default) prevents accidental single-point misconfiguration.

---

## 4. `audit_events` Database-Level Protection Against `UPDATE` and `DELETE`

### Current State
- **Application Layer Only:** [`AuditEventModel`](file:///e:/Projects/MatriX/backend/modules/audit/adapters/models.py) blocks updates and deletes via SQLAlchemy ORM listeners (`before_update`, `before_delete`).
- **Database Layer (`20261209_0002`):** Contains **no** `REVOKE UPDATE, DELETE, TRUNCATE` and **no** PostgreSQL append-only trigger. Both `postgres` (table owner) and default-granted `anon` / `authenticated` / `service_role` retain full `UPDATE`, `DELETE`, and `TRUNCATE` privileges.

### Required Database-Level Hardening
1. Revoke all privileges on `audit_events` from `anon`, `authenticated`, and `PUBLIC` (as part of global lockdown), and `REVOKE UPDATE, DELETE, TRUNCATE ON public.audit_events FROM service_role` (note: `postgres` as table owner can still modify unless blocked by a trigger or dedicated non-owner writer role).
2. Add an append-only PostgreSQL trigger (`BEFORE UPDATE OR DELETE OR TRUNCATE` — note statement-level `BEFORE TRUNCATE` + row-level `BEFORE UPDATE OR DELETE`) raising an exception, **with one critical foreign-key design check**:
   - In [`20261209_0002`](file:///e:/Projects/MatriX/backend/migrations/versions/20261209_0002_p1_identity_multi_tenant.py#L190-L201), `audit_events.actor_user_id` (`users.id`) and `audit_events.organization_id` (`organizations.id`) both specify `ON DELETE SET NULL`.
   - If a parent `user` or `organization` row is ever deleted at the SQL layer, PostgreSQL executes `UPDATE audit_events SET actor_user_id = NULL` (or `organization_id = NULL`). A blanket `BEFORE UPDATE` trigger would reject parent row deletion (`ON DELETE SET NULL`), whereas MatriX uses soft deactivation/status transitions in application services. Either preserve `ON DELETE SET NULL` compatibility (e.g., reject updates unless *only* `actor_user_id`/`organization_id` is transitioning to `NULL`, or change `ON DELETE NO ACTION` / rely on soft deactivation), and document that choice explicitly.

---

## 5. Minimum Safe Permission & RLS Strategy Compatible With MatriX Custom FastAPI Auth

MatriX uses **custom FastAPI authentication** (`Argon2id` + `PyJWT`) connecting through the single backend role **`postgres` (`rolbypassrls = true`)**. It does **NOT** use Supabase Auth (`auth.uid()`, `auth.jwt()`). Writing Supabase Auth RLS policies like `auth.uid() = user_id` would be dead/incorrect code.

The minimum safe, zero-friction database security strategy is:

1. **Block Direct Supabase Client API Access (`anon`, `authenticated`, `PUBLIC`):**
   - Execute for `postgres` (migration owner):
     ```sql
     ALTER DEFAULT PRIVILEGES FOR ROLE postgres IN SCHEMA public
       REVOKE ALL ON TABLES FROM anon, authenticated, PUBLIC;
     ALTER DEFAULT PRIVILEGES FOR ROLE postgres IN SCHEMA public
       REVOKE ALL ON SEQUENCES FROM anon, authenticated, PUBLIC;
     ALTER DEFAULT PRIVILEGES FOR ROLE postgres IN SCHEMA public
       REVOKE ALL ON FUNCTIONS FROM anon, authenticated, PUBLIC;
     ```
   - Revoke privileges on all created `public` tables (all 17 MatriX tables + `alembic_version`) and sequences from `anon`, `authenticated`, and `PUBLIC`:
     ```sql
     REVOKE ALL ON ALL TABLES IN SCHEMA public FROM anon, authenticated, PUBLIC;
     REVOKE ALL ON ALL SEQUENCES IN SCHEMA public FROM anon, authenticated, PUBLIC;
     REVOKE ALL ON ALL FUNCTIONS IN SCHEMA public FROM anon, authenticated, PUBLIC;
     ```
   *(Keep `USAGE` on schema `public` only if needed for extensions, or `REVOKE USAGE ON SCHEMA public FROM anon, authenticated, PUBLIC` if PostgREST on `public` is completely unused.)*
2. **Enable Deny-by-Default RLS on Every `public` Table:**
   - Enable `ALTER TABLE public.<table_name> ENABLE ROW LEVEL SECURITY;` on all 17 domain tables **and** `public.alembic_version`.
   - Create **zero permissive policies** for `anon` or `authenticated`. Because both roles have `rolbypassrls = false`, PostgreSQL denies all PostgREST `anon`/`authenticated` reads and writes even if grants were later misconfigured.
   - **Why FastAPI Still Works Seamlessly:** The backend role **`postgres`** owns the tables and has **`rolbypassrls = true`** (and do **not** apply `FORCE ROW LEVEL SECURITY` unless a separate policy/role exists). Therefore FastAPI, SQLAlchemy, and Alembic continue executing without Supabase Auth headers or session variables.
3. **Protect `audit_events` at the DB Layer:**
   - Add an append-only trigger on `public.audit_events` blocking `DELETE`, `TRUNCATE`, and arbitrary `UPDATE` (with explicit handling for `ON DELETE SET NULL` FK columns if parent deletion is ever needed).
4. **Operational Control (Supabase Dashboard / Keys):**
   - Never expose `service_role` (`rolbypassrls = true`) anywhere in frontend, client config, or logs.

---

## 6. Initial Migration Chain vs. Subsequent Migration

**Recommendation: Add as a new linear migration (`20261210_0009_supabase_security_rls_hardening.py`) BEFORE executing the initial `alembic upgrade head` — do NOT rewrite `20261209_0001`–`20261210_0008`.**

- **Why not edit `0001`–`0008`:** Migrations `20261209_0001` through `20261210_0008` already match SQLite/offline-SQL verification history and `Base.metadata`. Modifying historical migrations introduces divergence risk.
- **Why include `20261210_0009` *before* running `alembic upgrade head` (rather than waiting for a later slice):**
  - Alembic runs `0001` → `0009` in sequence in a single authorized migration execution.
  - There is **no exposed window** where tables exist in Supabase `public` with `anon`/`authenticated` default `ALL` grants and no RLS.
  - Keep PostgreSQL-specific `REVOKE` / `ALTER DEFAULT PRIVILEGES` / `ENABLE ROW LEVEL SECURITY` / trigger statements guarded by `if op.get_context().dialect.name == "postgresql":` so SQLite test environments continue running cleanly.

---

## 7. Conclusion & Readiness Recommendation

### Conclusion: **SAFE TO MIGRATE AFTER SPECIFIED CONTROLS**

Do not execute `alembic upgrade head` with only `20261209_0001`–`20261210_0008` while `pg_default_acl` grants `anon` and `authenticated` full privileges in `public`.

**Required Controls Before Running `alembic upgrade head`:**
1. Create migration **`20261210_0009`** (guarded for `postgresql` dialect) that:
   - Alters `postgres` default privileges in `public` to revoke `ALL` from `anon`, `authenticated`, and `PUBLIC` on tables, sequences, and functions.
   - Revokes `ALL` on all `public` tables (17 app tables + `alembic_version`), sequences, and functions from `anon`, `authenticated`, and `PUBLIC`.
   - Enables `ROW LEVEL SECURITY` (`ENABLE ROW LEVEL SECURITY`) with zero permissive policies (deny-by-default) on all 17 app tables and `alembic_version`.
   - Adds DB-level append-only protection (`audit_events` `BEFORE UPDATE OR DELETE OR TRUNCATE` trigger + privilege revocation).
2. Re-run offline SQL + preflight test checks, obtain Product Owner approval, execute `alembic upgrade head`, and verify live `pg_tables.rowsecurity = true` and zero `anon`/`authenticated` table privileges in `information_schema.role_table_grants`.
