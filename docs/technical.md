# MatriX — Technical Architecture & Implementation Reference

- **Last Updated:** 2026-12-11 (Supabase Initialization Documentation Checkpoint)
- **Scope Covered:** P0, P1, P1.1, CRM Slices 1–3, Supabase PostgreSQL Configuration Hardening, Migration `0009`, and Initial Development/Staging Supabase Database Initialization

---

## 1. System Topology & Confirmed Stack

| Layer | Implementation | Location |
|---|---|---|
| **Web Frontend** | Next.js 15 App Router, TypeScript, Tailwind CSS v4, CVA primitives (`components.json`), Geist | [apps/web](file:///e:/Projects/MatriX/apps/web) |
| **HTTP API Transport** | Python 3.12 + FastAPI, Pydantic v2 (`ConfigDict(extra="forbid")`), correlation IDs, CORS, safe `ErrorEnvelope` | [apps/api](file:///e:/Projects/MatriX/apps/api) |
| **Domain & Data Access** | Modular monolith services & SQLAlchemy repositories under fail-closed `TenantScopedRepository` | [backend/modules](file:///e:/Projects/MatriX/backend/modules), [backend/platform](file:///e:/Projects/MatriX/backend/platform) |
| **Migrations & DB** | Alembic single linear chain (`0001`–`0009`) targeting Supabase PostgreSQL (`psycopg` v3), `UTCDateTime`, `NAMING_CONVENTION`, `pool_recycle=1800` | [backend/migrations/versions](file:///e:/Projects/MatriX/backend/migrations/versions) |

---

## 2. Database Configuration, TLS & Alembic Wiring

- **Centralized URL Validation & Standardization ([`validate_and_normalize_postgres_url`](file:///e:/Projects/MatriX/backend/platform/persistence/database.py#L22-L67)):**
  - Enforces scheme `postgresql` / `postgresql+psycopg`, valid host, and `sslmode in {"require", "verify-ca", "verify-full"}` for all non-local hosts (`not in {"localhost", "127.0.0.1", "::1"}`), while allowing local PostgreSQL without `sslmode`.
  - Normalizes legacy `postgresql://` prefixes to `postgresql+psycopg://` without reassembling percent-encoded credentials or query parameters.
  - Invoked by both `Settings.validate_database_url` ([settings.py](file:///e:/Projects/MatriX/apps/api/src/config/settings.py)) and `DatabaseSessionManager.__init__`; `load_settings()` raises `ConfigurationError(...) from None` so tracebacks never expose Pydantic `input_value` secrets.
- **Connection Lifecycle ([database.py](file:///e:/Projects/MatriX/backend/platform/persistence/database.py)):**
  - `DatabaseConfig` configures `pool_pre_ping=True`, `pool_size=5`, `max_overflow=10`, `pool_timeout=30`, `connect_timeout=3`, `pool_recycle=1800`, and `dispose()` on FastAPI shutdown.
- **Alembic Environment ([env.py](file:///e:/Projects/MatriX/backend/migrations/env.py)):**
  - `Settings.model_config["env_file"]` is anchored to `apps/api/.env`; `env.py` resolves `DATABASE_URL` through centralized `load_settings()` (zero manual `.env` file reads, clean offline `--sql` fallback when unconfigured).
- **Environment Separation & Current Reported Database State:**
  - **Local Development vs. Shared Dev/Staging Supabase:** Local application development continues to use the locally configured development environment. The Supabase PostgreSQL database initialized in this milestone is the separate **development/staging integration database** (`APP_ENV=development` configuration). Production must use a separate Supabase project/database, and development/staging credentials or databases must never be used in production.
  - **Reported Engine, Transport & Revision State (Execution Report):** Per [MATRIX_SUPABASE_INITIAL_MIGRATION_EXECUTION.md](file:///e:/Projects/MatriX/docs/reports/MATRIX_SUPABASE_INITIAL_MIGRATION_EXECUTION.md) (reported execution evidence), the initialized development/staging Supabase database runs **PostgreSQL 17.12**, connects via SQLAlchemy + `psycopg` v3 (`postgresql+psycopg://`) with mandatory remote TLS (`sslmode=require`), and is at Alembic revision **`20261210_0009` (`20261209_0001`–`20261210_0009` applied)** with `18/18` `public` tables (`17` MatriX tables + `alembic_version`) protected by deny-by-default RLS and revoked `PUBLIC`/`anon`/`authenticated`/`service_role` privileges.
- **Database Security Limitations & Operational Considerations:**
  - **Elevated `postgres` Role (`BYPASSRLS`):** The current application connection connects as `postgres`, which holds elevated privileges (`BYPASSRLS`, `CREATEROLE`, `CREATEDB`, `pg_read_all_data`) and owns schema objects. Consequently, while Migration `0009` blocks direct Supabase Data API access (`anon`, `authenticated`, `service_role`), RLS does not constrain FastAPI runtime queries (`TenantScopedRepository` and service-layer RBAC remain authoritative). Before production deployment, DDL ownership (`matrix_migrator`) and least-privilege application execution (`matrix_runtime` without `BYPASSRLS`) must be separated (`FIND-IMP-03`).
  - **`extensions` Schema Function Defaults (`FIND-IMP-01`):** Schema `extensions` is owned by `postgres`; because `0009` revokes global `PUBLIC EXECUTE` on future functions created by `postgres`, future extensions or functions installed into `extensions` may require explicit `EXECUTE` grants for non-owner roles.
  - **Append-Only Audit Triggers vs. FKs (`FIND-IMP-02`):** `trg_audit_events_prevent_update_delete` and `trg_audit_events_prevent_truncate` enforce database-level immutability on `public.audit_events`, which blocks `ON DELETE SET NULL` cascading updates triggered by raw SQL hard deletes on referenced `users` or `organizations`. Soft deactivation (`is_active=False`, `status='suspended'`) remains the intended lifecycle pattern.
  - **Downgrade Baseline Assumptions (`FIND-IMP-04`):** `20261210_0009` downgrade restores baseline `anon`/`authenticated`/`service_role` grants statically; snapshot `pg_default_acl` and `relacl` prior to any future manual ACL changes.

---

## 3. Security, Authentication & Tenant Isolation

- **Custom FastAPI Authentication (`backend/modules/identity_access/`):**
  - Argon2id password hashing (`hash_password`, timing-safe `verify_dummy_password`), configurable failed-login lockout (`AUTH_MAX_LOGIN_ATTEMPTS`, `AUTH_LOCKOUT_MINUTES`).
  - Short-lived HS256 JWT access tokens (`sub`, `jti`, `sid`, `iss`, `aud`, `org_id`, `super_admin`) paired with SHA-256 hashed opaque rotating refresh tokens (`refresh_tokens`).
  - `has_active_family` validates active session families on every authenticated request for immediate revocation on logout or refresh-token reuse (`claim_for_rotation`).
  - **Dual Transport:** Browser clients use HttpOnly cookies (`matrix_access_token`, `matrix_refresh_token` scoped to `/api/v1/auth`) + double-submit `matrix_csrf_token` / `X-CSRF-Token` + `Origin`/`Referer` checks; raw tokens in JSON are suppressed whenever `Origin` or `Referer` is present, and allowed only via `X-Auth-Transport: bearer` for API/mobile clients.
- **Tenant Isolation (`apps/api/src/middleware/auth.py` & `backend/platform/persistence/tenant_guard.py`):**
  - `get_active_tenant_context` validates active `OrganizationModel` and `OrganizationMembershipModel` (`status == 'active'`), rejects path/`X-Organization-ID` mismatches (`403 TENANT_CONTEXT_MISMATCH`), and constructs server-authoritative `TenantContext`.
  - Every repository inherits `TenantScopedRepository.require_organization_id(tenant_context)` to fail closed if tenant context is absent.
  - Platform Super Admin is strictly CLI-provisioned (`provision_super_admin.py`) and isolated to `/api/v1/platform/overview`.
- **Centralized RBAC (`backend/platform/authorization/permissions.py`):**
  - Canonical `RoleCode` values: `owner`, `admin`, `manager`, `supervisor`, `auditor`, `employee` (unknown roles resolve to `frozenset()`).
  - `_ROLE_RANK` prevents Admins from modifying Owners or escalating roles above their own rank.
  - `supervisor`: team-scoped read-only on Leads & Opportunities (`crm.scope.team`, zero active teams fails closed, Accounts/Contacts fail closed `403`).
  - `auditor`: org-wide read-only (`crm.scope.org`) + redacted `GET /api/v1/organizations/{organization_id}/audit-events`.

---

## 4. Database Schema & Alembic Chain

Single linear revision chain (`20261209_0001` → `20261210_0009`):

1. `20261209_0001` — P0 empty baseline.
2. `20261209_0002` — `users`, `organizations`, `organization_memberships`, `refresh_tokens`, `audit_events`.
3. `20261209_0003` — `teams`, `team_memberships` (active partial unique index), `accounts`, `contacts`, `account_contacts` (active pair & single active primary partial unique indexes), `custom_field_definitions`, `custom_field_values` (explicit `account_id`/`contact_id` composite FKs + `fk_cfv_org_entity_def` + `ck_cfv_exactly_one_target`).
4. `20261209_0004` — `uq_teams_org_lower_name` case-insensitive team name uniqueness.
5. `20261209_0005` — `leads` + `custom_field_values.lead_id` target FK & check constraint update.
6. `20261209_0006` — Converts nullable composite `(organization_id, owner_membership_id / assigned_team_id)` FKs from `ON DELETE SET NULL` to `ON DELETE NO ACTION` and adds `ix_leads_org_active_email`.
7. `20261209_0007` — `crm_duplicate_rules` + `accounts.normalized_name`, `contacts.normalized_phone`, `leads.normalized_phone` (plus PostgreSQL backfill SQL).
8. `20261210_0008` — `pipelines`, `pipeline_stages` (`open`/`won`/`lost`, `required_fields_json`, `requires_lost_reason`), `opportunities` (`Numeric(18,4)` amount, composite `RESTRICT` pipeline/stage FKs, `NO ACTION` optional owner/team/Account/Contact/Lead FKs), and `custom_field_values.opportunity_id`.
9. `20261210_0009` — Supabase security lockdown (PostgreSQL dialect guarded, `pg_roles` guarded): global `ALTER DEFAULT PRIVILEGES FOR ROLE <current_user> REVOKE EXECUTE ON FUNCTIONS FROM PUBLIC`, `public` schema `ALTER DEFAULT PRIVILEGES` and `REVOKE ALL` on tables/sequences/functions from `PUBLIC`, `anon`, `authenticated`, `service_role`, deny-by-default `ENABLE ROW LEVEL SECURITY` on all 17 MatriX tables + `alembic_version`, `prevent_audit_events_mutation()` + `BEFORE UPDATE OR DELETE` / `BEFORE TRUNCATE` triggers on `audit_events`, and symmetric `downgrade()` restoration.

---

## 5. Implemented API Endpoints (`/api/v1`)

- **Health & Platform:** `GET /health`, `GET /ready`, `GET /platform/overview`.
- **Auth & Users:** `POST /auth/register`, `POST /auth/login`, `POST /auth/refresh`, `POST /auth/logout`, `GET /users/me`.
- **Organizations, Audit & Duplicate Rules:** `POST /organizations`, `GET /organizations`, `POST /organizations/switch`, `GET /organizations/{id}`, `PATCH /organizations/{id}`, `GET/POST/PATCH /organizations/{id}/members...`, `GET /organizations/{id}/audit-events`, `GET/PATCH /organizations/{id}/duplicate-rules`.
- **Teams:** `POST/GET/PATCH /teams`, `GET/POST/DELETE /teams/{id}/members`.
- **Custom Fields:** `POST/GET/PATCH /custom-fields`, `POST /custom-fields/{id}/archive` (12 types across `lead`, `account`, `contact`, `opportunity`).
- **Accounts, Contacts & Relationships:** CRUD + archive on `/accounts` and `/contacts`, plus `/accounts/{id}/contacts`, `.../end`, and `/contacts/{id}/accounts`.
- **Leads:** `POST /leads`, `GET /leads`, `GET /leads/{id}`, `PATCH /leads/{id}`, `POST /leads/{id}/archive`, `GET /leads/{id}/history`.
- **Pipelines & Opportunities:** `GET/POST/PATCH /pipelines`, `POST /pipelines/{id}/archive`, `POST/PATCH /pipelines/{id}/stages`, `.../reorder`, `.../deactivate`, `.../reactivate`, `POST/GET/PATCH /opportunities`, `POST /opportunities/{id}/transition`, `POST /opportunities/{id}/archive`, `GET /opportunities/{id}/history`.

---

## 6. Next.js Routes & Verification Commands

- **Routes:** `/` (`OrganizationWorkspace` + `BackendStatusPanel`), `/sign-in`, `/register`, `/leads` (`LeadWorkspace`), `/pipelines` (`PipelineWorkspace`), `/opportunities` (`OpportunityWorkspace`).
- **Backend Verification (`81 passed`):** `cd apps/api && .\.venv\Scripts\pytest.exe tests -v -ra` and `.\apps\api\.venv\Scripts\pytest.exe tests\integration -v -ra` (`2 passed`).
- **Frontend Verification (`20 passed`):** `cd apps/web && npm.cmd test && npm.cmd run typecheck && npm.cmd run lint && npm.cmd run build`.
- **Migration Verification:** `cd apps/api && .\.venv\Scripts\alembic.exe history && .\.venv\Scripts\alembic.exe upgrade head --sql && .\.venv\Scripts\alembic.exe downgrade 20261210_0009:base --sql`.
