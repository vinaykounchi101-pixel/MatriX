# MatriX — Technical Architecture & Implementation Reference

**Last Updated:** 2026-12-10  
**Scope Covered:** P0, P1, P1.1, CRM Slices 1, 1A, 2, 2A, 2B, 2B.1, 2B.2, and 3

---

## 1. System Topology & Confirmed Stack

| Layer | Implementation | Location |
|---|---|---|
| **Web Frontend** | Next.js 15 App Router, TypeScript, Tailwind CSS v4, shadcn/ui-compatible primitives, Geist | [apps/web](file:///e:/Projects/MatriX/apps/web) |
| **HTTP API Transport** | Python 3.12 + FastAPI, Pydantic v2 (`ConfigDict(extra="forbid")`), correlation IDs, CORS, safe `ErrorEnvelope` | [apps/api](file:///e:/Projects/MatriX/apps/api) |
| **Domain & Data Access** | Modular monolith services & SQLAlchemy repositories under fail-closed `TenantScopedRepository` | [backend/modules](file:///e:/Projects/MatriX/backend/modules), [backend/platform](file:///e:/Projects/MatriX/backend/platform) |
| **Migrations & DB** | Alembic single linear chain targeting Supabase PostgreSQL (`psycopg` v3), `UTCDateTime`, `NAMING_CONVENTION` | [backend/migrations/versions](file:///e:/Projects/MatriX/backend/migrations/versions) |

---

## 2. Security, Authentication & Tenant Isolation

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

## 3. Database Schema & Alembic Chain

Single linear revision chain (`20261209_0001` → `20261210_0008`):

1. `20261209_0001` — P0 empty baseline.
2. `20261209_0002` — `users`, `organizations`, `organization_memberships`, `refresh_tokens`, `audit_events`.
3. `20261209_0003` — `teams`, `team_memberships` (active partial unique index), `accounts`, `contacts`, `account_contacts` (active pair & single active primary partial unique indexes), `custom_field_definitions`, `custom_field_values` (explicit `account_id`/`contact_id` composite FKs + `fk_cfv_org_entity_def` + `ck_cfv_exactly_one_target`).
4. `20261209_0004` — `uq_teams_org_lower_name` case-insensitive team name uniqueness.
5. `20261209_0005` — `leads` + `custom_field_values.lead_id` target FK & check constraint update.
6. `20261209_0006` — Converts nullable composite `(organization_id, owner_membership_id / assigned_team_id)` FKs from `ON DELETE SET NULL` to `ON DELETE NO ACTION` and adds `ix_leads_org_active_email`.
7. `20261209_0007` — `crm_duplicate_rules` + `accounts.normalized_name`, `contacts.normalized_phone`, `leads.normalized_phone` (plus PostgreSQL backfill SQL).
8. `20261210_0008` — `pipelines`, `pipeline_stages` (`open`/`won`/`lost`, `required_fields_json`, `requires_lost_reason`), `opportunities` (`Numeric(18,4)` amount, composite `RESTRICT` pipeline/stage FKs, `NO ACTION` optional owner/team/Account/Contact/Lead FKs), and `custom_field_values.opportunity_id`.

---

## 4. Implemented API Endpoints (`/api/v1`)

- **Health & Platform:** `GET /health`, `GET /ready`, `GET /platform/overview`.
- **Auth & Users:** `POST /auth/register`, `POST /auth/login`, `POST /auth/refresh`, `POST /auth/logout`, `GET /users/me`.
- **Organizations, Audit & Duplicate Rules:** `POST /organizations`, `GET /organizations`, `POST /organizations/switch`, `GET /organizations/{id}`, `PATCH /organizations/{id}`, `GET/POST/PATCH /organizations/{id}/members...`, `GET /organizations/{id}/audit-events`, `GET/PATCH /organizations/{id}/duplicate-rules`.
- **Teams:** `POST/GET/PATCH /teams`, `GET/POST/DELETE /teams/{id}/members`.
- **Custom Fields:** `POST/GET/PATCH /custom-fields`, `POST /custom-fields/{id}/archive` (12 types across `lead`, `account`, `contact`, `opportunity`).
- **Accounts, Contacts & Relationships:** CRUD + archive on `/accounts` and `/contacts`, plus `/accounts/{id}/contacts`, `.../end`, and `/contacts/{id}/accounts`.
- **Leads:** `POST /leads`, `GET /leads`, `GET /leads/{id}`, `PATCH /leads/{id}`, `POST /leads/{id}/archive`, `GET /leads/{id}/history`.
- **Pipelines & Opportunities:** `GET/POST/PATCH /pipelines`, `POST /pipelines/{id}/archive`, `POST/PATCH /pipelines/{id}/stages`, `.../reorder`, `.../deactivate`, `.../reactivate`, `POST/GET/PATCH /opportunities`, `POST /opportunities/{id}/transition`, `POST /opportunities/{id}/archive`, `GET /opportunities/{id}/history`.

---

## 5. Next.js Routes & Verification Commands

- **Routes:** `/` (`OrganizationWorkspace` + `BackendStatusPanel`), `/sign-in`, `/register`, `/leads` (`LeadWorkspace`), `/pipelines` (`PipelineWorkspace`), `/opportunities` (`OpportunityWorkspace`).
- **Backend Verification:** `cd apps/api && .\.venv\Scripts\python.exe -m pytest -v -ra` and `.\apps\api\.venv\Scripts\python.exe -m pytest tests\integration -v -ra`.
- **Frontend Verification:** `cd apps/web && npm.cmd test && npm.cmd run typecheck && npm.cmd run lint && npm.cmd run build`.
- **Migration Verification:** `cd apps/api && .\.venv\Scripts\alembic.exe history && .\.venv\Scripts\alembic.exe upgrade head --sql`.
