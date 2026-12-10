# MatriX — Supabase Initial Migration Execution Evidence Report

- **Report Date:** 2026-12-11
- **Migration Baseline Recorded:** `20261209_0001` → `20261210_0009`
- **Target Report Path:** [`docs/reports/MATRIX_SUPABASE_INITIAL_MIGRATION_EXECUTION.md`](file:///e:/Projects/MatriX/docs/reports/MATRIX_SUPABASE_INITIAL_MIGRATION_EXECUTION.md)

> **Evidence Classification:** All database execution outputs, catalog state, trigger rejection test outputs, and runtime HTTP health/readiness results recorded below are **reported execution evidence** from the authorized initial migration execution report, **not independently verified during this documentation-only task**.

---

## 1. Purpose and Scope

This report preserves the execution evidence for the Product Owner-authorized initial schema and security lockdown migration (`alembic upgrade head`, revisions `20261209_0001` through `20261210_0009`) against the MatriX **development/staging Supabase PostgreSQL database**, together with post-migration security, immutability, and API health/readiness verification results.

Scope is strictly limited to documenting the reported initial database initialization of the development/staging integration instance. No migrations, database queries, downgrades, or code edits were executed while authoring this documentation checkpoint.

---

## 2. Target Environment (Redacted)

| Attribute | Reported Value |
|---|---|
| **Environment Role** | Development / staging Supabase integration database (separate from local app development and separate from future production) |
| **Configured `APP_ENV`** | `development` (`APP_NAME=MatriX API`) |
| **Database Engine** | PostgreSQL `17.12` |
| **SQLAlchemy / Driver Scheme** | `postgresql+psycopg` (`psycopg` v3) |
| **TLS Enforcement** | `sslmode=require` (validated by `Settings` and `validate_and_normalize_postgres_url`) |
| **Database / Role Identifiers** | Database `postgres`, role `postgres` (hostnames, project references, credentials, and URLs omitted) |

---

## 3. Pre-Migration State

According to the reported execution evidence prior to `alembic upgrade head`:
- `PUBLIC_TABLE_COUNT=0` (`PUBLIC_TABLES=[]`) — the `public` schema contained zero MatriX application tables.
- `ALEMBIC_VERSION_REGCLASS=None` — `public.alembic_version` did not exist.
- Repository Alembic head was confirmed at `20261210_0009 (head)`.

---

## 4. Prechecks

According to the reported execution evidence:
- Initial precondition checks exited with code `1` twice prior to completion.
- Subsequent corrected/final prechecks exited with code `0` and confirmed:
  - Non-production target (`APP_ENV=development`),
  - Validated `postgresql+psycopg` scheme with `sslmode=require`,
  - Target engine `PostgreSQL 17.12`,
  - Uninitialized database state (`0` tables in `public`, `public.alembic_version` absent),
  - Expected repository head `20261210_0009 (head)`.

---

## 5. Migration Execution

Reported execution evidence for `alembic upgrade head` (run against the development/staging Supabase database after prechecks passed):
- **Exit Status:** `0` (`INFO [alembic.runtime.migration] Context impl PostgresqlImpl`, transactional DDL).
- **Revisions Applied in Order (`20261209_0001` → `20261210_0009`):**
  1. `20261209_0001` — P0 empty baseline revision for Alembic verification.
  2. `20261209_0002` — P1 identity, multi-tenant organizations, memberships, refresh tokens, and audit events.
  3. `20261209_0003` — CRM Foundation Slice 1: teams, accounts, contacts, `account_contacts`, and custom fields.
  4. `20261209_0004` — Slice 1A: case-insensitive unique team names per organization.
  5. `20261209_0005` — Slice 2: `leads` table and `custom_field_values` lead target foreign key.
  6. `20261209_0006` — Slice 2A: composite FK `ON DELETE` actions and Lead active email uniqueness.
  7. `20261209_0007` — Slice 2B: tenant duplicate rules table and normalized CRM match columns.
  8. `20261210_0008` — Slice 3: configurable pipelines, stages, opportunities, and opportunity custom-field target.
  9. `20261210_0009` — Supabase security lockdown: revoke API role privileges, enable RLS, and protect `audit_events`.

---

## 6. Post-Migration Verification

Reported post-migration catalog and Alembic checks:
- `alembic current` reported `20261210_0009 (head)`.
- `public.alembic_version` reported `['20261210_0009']`.
- All `18` expected tables existed in `public`:
  `account_contacts`, `accounts`, `alembic_version`, `audit_events`, `contacts`, `crm_duplicate_rules`, `custom_field_definitions`, `custom_field_values`, `leads`, `opportunities`, `organization_memberships`, `organizations`, `pipeline_stages`, `pipelines`, `refresh_tokens`, `team_memberships`, `teams`, and `users`.

---

## 7. RLS and Privilege Verification

Reported execution evidence for Row-Level Security, direct grants, and default ACLs:
- **RLS Enabled (`18/18`):** `pg_tables.rowsecurity = True` reported on all `18` `public` tables (17 MatriX tables plus `alembic_version`).
- **Direct Table Grants:** `information_schema.role_table_grants` in `public` returned `0` rows for `PUBLIC`, `anon`, `authenticated`, and `service_role`.
- **Direct Routine Grants:** `information_schema.role_routine_grants` in `public` returned `0` rows for `PUBLIC`, `anon`, `authenticated`, and `service_role`.
- **Object ACLs:** `pg_class.relacl` reported `{postgres=arwdDxtm/postgres}` across all `18` tables; `public.prevent_audit_events_mutation()` `proacl` reported `{postgres=X/postgres}`.
- **Default ACLs (`pg_default_acl` for `postgres`):**
  - `<GLOBAL>` (`f`): `{postgres=X/postgres}`
  - `public` (`f`): `{postgres=X/postgres}`
  - `public` (`r`): `{postgres=arwdDxtm/postgres}`
  - `public` (`S`): `{postgres=rwU/postgres}`
  - Matched [MATRIX_MIGRATION_0009_FINAL_SECURITY_IMPACT_REVIEW.md](file:///e:/Projects/MatriX/docs/reports/MATRIX_MIGRATION_0009_FINAL_SECURITY_IMPACT_REVIEW.md); `storage` default ACLs remained untouched.

---

## 8. Audit Immutability Trigger Tests

Reported execution evidence for `public.audit_events` immutability triggers:
- **Triggers Confirmed Present:**
  - `trg_audit_events_prevent_update_delete` (`BEFORE DELETE OR UPDATE ON public.audit_events FOR EACH ROW EXECUTE FUNCTION prevent_audit_events_mutation()`)
  - `trg_audit_events_prevent_truncate` (`BEFORE TRUNCATE ON public.audit_events FOR EACH STATEMENT EXECUTE FUNCTION prevent_audit_events_mutation()`)
- **Rollback-Only Trigger Rejection Results:** Inside an outer transaction rolled back upon completion (with nested savepoints and a synthetic test row inserted only within the uncommitted transaction):
  - `UPDATE`: **REJECTED** (`audit_events is append-only: UPDATE operations are prohibited`)
  - `DELETE`: **REJECTED** (`audit_events is append-only: DELETE operations are prohibited`)
  - `TRUNCATE`: **REJECTED** (`audit_events is append-only: TRUNCATE operations are prohibited`)
- **Post-Rollback Cleanup:** All synthetic test data was rolled back; reported `public.audit_events` row count after rollback was `0`.

---

## 9. FastAPI Health and Readiness Verification

Reported execution evidence from FastAPI runtime verification against the initialized development/staging database:
- `GET /api/v1/health` → HTTP **`200`** (`status: "ok"`, `service: "MatriX API"`, `environment: "development"`).
- `GET /api/v1/ready` → HTTP **`200`** (`status: "ready"`, `database: "connected"`).

---

## 10. Git and Production Safety Checks

According to the reported execution evidence:
- **No Code or Migration Changes:** Zero application source files, tests, configuration files, or Alembic migrations were modified during migration execution.
- **No Git Commit or Push:** No commit or push occurred during migration execution.
- **Production Isolation:** The production environment/database was not touched; no downgrade was executed; `.env` and credentials were neither read nor exposed.

---

## 11. Limitations and Outstanding Actions

1. **Runtime `postgres` Role (`BYPASSRLS`):** FastAPI currently connects as `postgres` (`BYPASSRLS`, `CREATEROLE`, `CREATEDB`, `pg_read_all_data`), so tenant isolation within FastAPI relies on application-layer guards (`TenantScopedRepository`, RBAC, composite FKs) rather than database RLS. Separating `matrix_migrator` and a least-privilege `matrix_runtime` role is required before production (`FIND-IMP-03`).
2. **Separate Production Database Required:** This initialization applies strictly to the development/staging integration Supabase instance. Production must provision a separate Supabase project/database with distinct credentials.
3. **Operational Caveats Retained (`FIND-IMP-01`, `FIND-IMP-02`, `FIND-IMP-04`):**
   - Future functions or extensions installed into `postgres`-owned `extensions` may require explicit `EXECUTE` grants for non-owner roles.
   - Append-only triggers block `ON DELETE SET NULL` cascading updates if referenced `users` or `organizations` are hard-deleted in SQL; soft deactivation remains the intended path.
   - Snapshot `pg_default_acl` and `relacl` before any future manual ACL modifications.
4. **Pending Application & Live-DB Test Work:** Pre-Slice-4 backlog items (`FIND-001`–`004`, `FIND-006`, `CrmService`/`TeamService`/`PipelineService` alignment), missing Web CRM workspaces, live PostgreSQL integration/concurrency test execution, and Slice 4 remain open in [`docs/progress.md`](file:///e:/Projects/MatriX/docs/progress.md).

---

## 12. Final Result

**COMPLETED (REPORTED EXECUTION EVIDENCE RECORDED):** The MatriX development/staging Supabase PostgreSQL (`17.12`) integration database is documented as initialized through Alembic revision `20261210_0009` with `18/18` RLS-enabled `public` tables, zero direct grants for `PUBLIC`/`anon`/`authenticated`/`service_role`, verified rollback-only `audit_events` immutability trigger rejections, and HTTP `200` responses on FastAPI `/api/v1/health` and `/api/v1/ready`.
