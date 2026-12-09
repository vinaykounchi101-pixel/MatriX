# MatriX — Final P1.1 Independent Code-Level Security Audit

**Audit Date:** 9 December 2026  
**Audit Mode:** Read-only code, architecture, and test verification  
**Target Baseline:** MatriX P1 + P1.1 Identity & Multi-Tenant Foundation (`apps/api`, `backend`, `apps/web`, `tests`)  
**Authoritative Reference:** [AGENTS.md](AGENTS.md), [MatriX_SRS_v1.1_Consolidated_Final.md](docs/MatriX_SRS_v1.1_Consolidated_Final.md) (v1.2), [MatriX_PRD_Consolidated_v1.1.md](docs/MatriX_PRD_Consolidated_v1.1.md), [MatriX_TDD_v0.1_Draft.md](docs/MatriX_TDD_v0.1_Draft.md)

---

## 1. Executive Summary

An independent, read-only code-level audit of the MatriX P1 and P1.1 implementation was conducted across authentication, token/cookie transport, multi-tenant isolation, RBAC, ownership integrity, audit trail persistence, concurrency controls, database migrations, and frontend integration.

- **Overall Assessment:** Core backend security controls—Argon2id password hashing, HS256 JWT validation with `sid` session-family revocation checks, SHA-256-hashed rotating refresh tokens with atomic claiming and reuse family revocation, browser JSON token omission, RBAC privilege-escalation prevention, fail-closed tenant isolation, and Platform Super Admin separation—are soundly implemented and backed by automated tests.
- **P1.1 Closure Readiness:** **Ready for closure** with **0 Critical** and **0 unresolved High** application-level defects.
- **P2 Authorization Decision:** **CONDITIONAL GO** — P2 (Universal CRM Foundation) may begin immediately while resolving 1 Medium deployment-topology cookie/CSRF finding (`FIND-001`), 3 Low/Informational code refinements (`FIND-002`–`FIND-004`), and the 5 deferred Supabase PostgreSQL infrastructure verifications prior to staging/production release.

---

## 2. Files and Components Inspected

### Backend (`apps/api/` and `backend/`)
- [apps/api/src/config/settings.py](apps/api/src/config/settings.py) — env-driven settings and startup validation
- [apps/api/src/entrypoint/app_factory.py](apps/api/src/entrypoint/app_factory.py) — FastAPI lifecycle, CORS, middleware wiring
- [apps/api/src/middleware/auth.py](apps/api/src/middleware/auth.py) — JWT/cookie extraction, CSRF/Origin validation, session-family check, tenant context resolution, RBAC & Super Admin guards
- [apps/api/src/middleware/error_handling.py](apps/api/src/middleware/error_handling.py) — exception-to-JSON envelope mapping
- [apps/api/src/routes/v1/auth.py](apps/api/src/routes/v1/auth.py) — `/auth/register`, `/auth/login`, `/auth/refresh`, `/auth/logout`
- [apps/api/src/routes/v1/users.py](apps/api/src/routes/v1/users.py) — `/users/me`
- [apps/api/src/routes/v1/organizations.py](apps/api/src/routes/v1/organizations.py) — organization and membership routes
- [apps/api/src/routes/v1/platform_admin.py](apps/api/src/routes/v1/platform_admin.py) — `/platform/overview`
- [backend/modules/identity_access/domain/password.py](backend/modules/identity_access/domain/password.py) — Argon2id hashing & dummy verification
- [backend/modules/identity_access/domain/tokens.py](backend/modules/identity_access/domain/tokens.py) — `JwtAccessTokenService` & opaque token helpers
- [backend/modules/identity_access/adapters/repositories.py](backend/modules/identity_access/adapters/repositories.py) — user & refresh token repositories
- [backend/modules/identity_access/application/auth_service.py](backend/modules/identity_access/application/auth_service.py) — registration, login, refresh rotation, logout, `/users/me`
- [backend/modules/identity_access/cli/provision_super_admin.py](backend/modules/identity_access/cli/provision_super_admin.py) — CLI Super Admin provisioning
- [backend/modules/organization/adapters/repositories.py](backend/modules/organization/adapters/repositories.py) — tenant-scoped org & membership repositories
- [backend/modules/organization/application/organization_service.py](backend/modules/organization/application/organization_service.py) — org creation, switching, RBAC, last-owner protection
- [backend/modules/audit/adapters/models.py](backend/modules/audit/adapters/models.py) & [audit_repository.py](backend/modules/audit/adapters/audit_repository.py) — audit model & repository
- [backend/platform/authorization/permissions.py](backend/platform/authorization/permissions.py) — central RBAC catalog
- [backend/platform/context/request_context.py](backend/platform/context/request_context.py) & [tenant_guard.py](backend/platform/persistence/tenant_guard.py) — tenant context & repository guard
- [backend/migrations/versions/20261209_0002_p1_identity_multi_tenant.py](backend/migrations/versions/20261209_0002_p1_identity_multi_tenant.py) — P1 schema migration

### Frontend (`apps/web/`)
- [apps/web/src/lib/api/client.ts](apps/web/src/lib/api/client.ts) — `MatrixApiClient` (`credentials: "include"`, `X-CSRF-Token`, error mapping)
- [apps/web/src/features/auth/auth-context.tsx](apps/web/src/features/auth/auth-context.tsx) — `AuthProvider`, silent refresh, logout
- [apps/web/src/features/auth/sign-in-form.tsx](apps/web/src/features/auth/sign-in-form.tsx) & [register-form.tsx](apps/web/src/features/auth/register-form.tsx)
- [apps/web/src/features/organizations/organization-workspace.tsx](apps/web/src/features/organizations/organization-workspace.tsx) — org switching, creation, role-gated member view

---

## 3. Findings

### `FIND-001` — Cross-Origin Cookie & Double-Submit CSRF Incompatibility Across Separate Hosting Origins
- **Severity:** **Medium**
- **Affected Files & Functions:** `apps/api/src/routes/v1/auth.py` (`set_auth_cookies`), `apps/web/src/lib/api/client.ts` (`readBrowserCookie("matrix_csrf_token")`), `.env.example`
- **Actual Weakness:** FastAPI sets `matrix_access_token` (`HttpOnly=True`, `SameSite=Lax`), `matrix_refresh_token` (`HttpOnly=True`, `SameSite=Lax`, `Path=/api/v1/auth`), and `matrix_csrf_token` (`HttpOnly=False`, `SameSite=Lax`) on the backend origin. When the Next.js frontend and FastAPI backend are served from different origins/sites—such as Vercel (`*.vercel.app`) vs. Render (`*.onrender.com`), or `http://localhost:3000` vs. `http://127.0.0.1:8000` in `.env.example`—two issues occur in real browsers:
  1. `document.cookie` on the frontend origin cannot read `matrix_csrf_token` set on the backend host, so `MatrixApiClient` omits `X-CSRF-Token` on `POST`/`PATCH` mutations and FastAPI rejects them with `403 CSRF_VALIDATION_FAILED`.
  2. Across distinct public-suffix sites (`vercel.app` ↔ `onrender.com`), `SameSite=Lax` cookies are withheld on cross-site `fetch()` requests.
- **Reproduction Evidence:** Code inspection of `client.ts` lines 44–56 & 95–100 (`readBrowserCookie("matrix_csrf_token")`) vs. `auth.py` lines 66–96 (`response.set_cookie(..., domain=None, samesite=settings.AUTH_COOKIE_SAMESITE)`) vs. `.env.example` (`CORS_ALLOWED_ORIGINS=http://localhost:3000`, `NEXT_PUBLIC_API_BASE_URL=http://127.0.0.1:8000`). Unit/TestClient tests use single-origin `testserver` or mocked `fetch` and did not catch this cross-origin browser behavior.
- **Potential Impact:** Browser mutations (refresh, logout, organization create/switch, member add/update) fail with `403 CSRF_VALIDATION_FAILED` or unauthenticated `401` when deployed across separate Vercel and Render origins without same-origin proxying or shared-site domain configuration.
- **Recommended Remediation:** Before staging/production deployment, either (a) route `/api/v1/*` through a same-origin Next.js BFF/rewrite proxy so cookies and CSRF are strictly first-party same-origin (`SameSite=Lax`), or (b) host frontend and backend on subdomains of a single root domain (`app.<domain>` + `api.<domain>`) with configurable cookie `Domain` or return the CSRF token via a header/endpoint readable by the frontend JS instead of `document.cookie`.
- **Blocks P2?** **No** (P2 backend/CRM development and same-origin local testing are unaffected; must be resolved before cross-origin Vercel + Render staging verification).

---

### `FIND-002` — Initial Organization Creation Executes Redundant Double Switch
- **Severity:** **Low**
- **Affected Files & Functions:** `apps/web/src/features/organizations/organization-workspace.tsx` (`handleCreateOrganization`, lines 86–92) and `apps/api/src/routes/v1/organizations.py` (`create_organization`, lines 77–99)
- **Actual Weakness:** When a cookie-authenticated user with no active organization creates their first organization, `POST /api/v1/organizations` already calls `service.switch_organization(...)` and sets the `matrix_access_token` cookie, after which `handleCreateOrganization` immediately calls `matrixApiClient.switchOrganization(created.id)`.
- **Reproduction Evidence:** Direct code trace of `organizations.py` lines 77–99 and `organization-workspace.tsx` lines 86–91.
- **Potential Impact:** Emits two `tenant.switch` audit events and performs an extra round-trip on first organization creation; no security vulnerability.
- **Recommended Remediation:** Keep `create_organization` purely responsible for org creation (or skip the second client-side `switchOrganization` call when `activeOrgId` was `null`).
- **Blocks P2?** **No**

---

### `FIND-003` — `lock_organization_for_update` Acquired After Initial Membership Read in `update_member`
- **Severity:** **Low**
- **Affected Files & Functions:** `backend/modules/organization/application/organization_service.py` (`update_member`, lines 317 vs. 352)
- **Actual Weakness:** `update_member` reads `membership` via `get_scoped_membership_by_id` at line 317 before acquiring `lock_organization_for_update(tenant_ctx)` at line 352. While `count_active_owners` (line 364) executes *after* the lock (protecting against zero-owner races under PostgreSQL `READ COMMITTED`), two concurrent updates targeting the **same** membership row could allow the second transaction to evaluate RBAC/status using a pre-lock snapshot of `membership`.
- **Reproduction Evidence:** Code trace of `organization_service.py` lines 317–368.
- **Potential Impact:** Low-probability lost update if two admins concurrently modify the exact same membership row at the same instant; last-owner invariant remains protected.
- **Recommended Remediation:** Acquire `self._orgs.lock_organization_for_update(tenant_ctx)` immediately after permission validation (`ORG_MEMBERS_MANAGE`) and before `get_scoped_membership_by_id`.
- **Blocks P2?** **No**

---

### `FIND-004` — `GET /api/v1/users/me` Silently Ignores Unauthorized `X-Organization-ID` Header
- **Severity:** **Low / Informational**
- **Affected Files & Functions:** `apps/api/src/routes/v1/users.py` (`get_me`, lines 38–52), `backend/modules/identity_access/application/auth_service.py` (`get_current_user_profile`, lines 387–424)
- **Actual Weakness:** Unlike tenant-scoped routes using `get_active_tenant_context` (which return `403 ORGANIZATION_ACCESS_DENIED` and log `tenant.access.denied`), passing a forged `X-Organization-ID` header to `GET /api/v1/users/me` returns `200 OK` with `active_organization_id: null`, `active_role_code: null`, and `active_permissions: []`.
- **Reproduction Evidence:** Code trace of `users.py` lines 38–52 and `auth_service.py` lines 393–424.
- **Potential Impact:** No cross-tenant data is exposed (safe fail-closed output), but forged `X-Organization-ID` probes on `/users/me` are not denied with `403` or recorded as `tenant.access.denied`.
- **Recommended Remediation:** If `X-Organization-ID` is explicitly provided on `/users/me` and does not match an active membership of the caller, optionally raise `403 ORGANIZATION_ACCESS_DENIED` and record `tenant.access.denied`.
- **Blocks P2?** **No**

---

### `FIND-005` — ORM-Level Audit Immutability vs. Database-Level Privilege Enforcement
- **Severity:** **Informational**
- **Affected Files & Functions:** `backend/modules/audit/adapters/models.py` (`_prevent_audit_update`, `_prevent_audit_delete`)
- **Actual Weakness:** Application-level SQLAlchemy `before_update`/`before_delete` hooks block ORM mutations/deletes, but cannot prevent raw SQL `UPDATE`/`DELETE` executed outside the ORM or by an overly privileged DB role.
- **Reproduction Evidence:** Code trace of `models.py` lines 42–49 and migration `20261209_0002` (no DB-level trigger or `REVOKE UPDATE, DELETE` DDL).
- **Potential Impact:** Compromised or direct DB sessions with table owner privileges could still alter `audit_events`.
- **Recommended Remediation:** Enforce `REVOKE UPDATE, DELETE ON audit_events` for the application database role (and/or a PostgreSQL trigger) during Supabase production hardening.
- **Blocks P2?** **No**

---

### `FIND-006` — Per-Account Lockout Only; No Distributed Per-IP Rate Limiting
- **Severity:** **Informational**
- **Affected Files & Functions:** `backend/modules/identity_access/application/auth_service.py` (`login`, lines 168–203)
- **Actual Weakness:** Brute-force lockout protects individual accounts (`users.failed_login_attempts`, `users.locked_until`), and `failed_login_attempts` resets only on successful login (not immediately when `locked_until` expires). There is no per-IP or distributed credential-stuffing rate limiter in FastAPI.
- **Reproduction Evidence:** Code trace of `auth_service.py` lines 168–207.
- **Potential Impact:** Credential-stuffing attacks rotating across many distinct accounts from one IP are not throttled by the application layer.
- **Recommended Remediation:** Add edge/gateway rate limiting (Render/Cloudflare/WAF or a dedicated rate-limit store) before public launch; optionally reset `failed_login_attempts` when `locked_until <= now`.
- **Blocks P2?** **No**

---

## 4. Security Control Verification

| Audit Category | Status | Evidence & Notes |
|---|---|---|
| **A. Authentication & Session Security** | **PASS** | Argon2id + dummy verification (`password.py`); JWT signature/`exp`/`iss`/`aud`/`sub`/`jti`/`sid` validation (`tokens.py`); immediate `has_active_family` revocation check on every request (`middleware/auth.py`); atomic `claim_for_rotation` + reuse family revocation; atomic failed-login counter; active user check (`ACCOUNT_INACTIVE`). |
| **B. Browser & API Token Security** | **PARTIAL** | **PASS:** Zero `localStorage`/`sessionStorage` token use in `apps/web/src/`; browser responses omit raw tokens (`response_model_exclude_none=True`, `_is_bearer_transport`); `HttpOnly` + `X-CSRF-Token` + `Origin`/`Referer` checks enforced; Bearer transport preserved. **PARTIAL:** Cross-origin Vercel ↔ Render cookie/CSRF reading fails without proxy or shared root domain (`FIND-001`). |
| **C. Multi-Tenant Isolation** | **PASS** | Path/header/JWT resolution in `get_active_tenant_context`; path vs. `X-Organization-ID` mismatch rejected (`403 TENANT_CONTEXT_MISMATCH`); suspended orgs & memberships rejected; `TenantScopedRepository` fails closed; Super Admin separated from tenant memberships (`test_tenant_isolation.py`, `test_security_hardening.py`). Minor consistency note on `/users/me` (`FIND-004`). |
| **D. RBAC & Organization Ownership** | **PASS** | Central `ROLE_PERMISSIONS` enforced in routes and `OrganizationService`; anti-escalation rank check blocks admin → owner promotion/edits; last active owner protected (`409`); ownership transfer updates `organizations.owner_user_id`; atomic org + owner creation; CLI-only Super Admin provisioning (`test_organizations_rbac.py`, `test_security_hardening.py`). Minor lock ordering note (`FIND-003`). |
| **E. Audit Integrity** | **PARTIAL** | **PASS (App Layer):** Auth, org, membership, tenant denial, RBAC denial, and platform denial events logged transactionally with `correlation_id`; metadata sanitized via `_redact_mapping`; ORM `before_update`/`before_delete` hooks block mutation/deletion. **PARTIAL (DB Layer):** PostgreSQL `REVOKE UPDATE, DELETE` not yet applied (`FIND-005`). |
| **F. Error Handling & Data Integrity** | **PASS** | `IntegrityError` handled with `rollback()` → `409 ConflictError`; global error handlers return safe `ErrorEnvelope` without stack traces or secrets; `DatabaseSessionManager` closes sessions in `finally`; missing DB fails closed (`503`). |
| **G. Frontend Auth Integration** | **PASS** | `/sign-in`, `/register`, logout, org switching (clearing scoped `members` state), silent refresh on `TOKEN_EXPIRED` and cookie-evicted `AUTHENTICATION_REQUIRED` (`p1-auth-workspace.test.tsx`), role-gated UI backed by server RBAC, zero raw token storage. |
| **H. Concurrency & Abuse Protection** | **PARTIAL** | **PASS (Atomic SQL):** Atomic refresh claim (`claim_for_rotation`), atomic failed-login increment, PostgreSQL `SELECT ... FOR UPDATE` helper (`lock_organization_for_update`). **NOT VERIFIED / PARTIAL:** Live PostgreSQL concurrent transaction behavior untested (SQLite single-writer only); no per-IP edge rate limiting (`FIND-006`). |
| **I. Database & Migration Readiness** | **PASS (Offline) / BLOCKED (Live)** | Revision `20261209_0002` FKs, composite `(organization_id, id)` and `(organization_id, user_id)` constraints, indexes, UUIDs, and `UTCDateTime` verified offline; live PostgreSQL execution deferred. |

---

## 5. Test Execution Results (Read-Only Run)

All commands executed against the unmodified codebase:

| Suite / Check | Exact Command | Result | Warnings / Notes |
|---|---|---|---|
| **Backend unit, auth, RBAC, tenancy & security** | `Set-Location apps\api; .\.venv\Scripts\python.exe -m pytest -ra` | **36 passed, 0 failed, 0 skipped** (`4.80s`) | 1 `StarletteDeprecationWarning` (`httpx` vs `httpx2` in `fastapi.testclient`). Runs against in-memory SQLite (`PRAGMA foreign_keys=ON`). |
| **Cross-surface integration contract** | `apps\api\.venv\Scripts\python.exe -m pytest tests\integration -ra` | **1 passed, 0 failed, 0 skipped** (`1.17s`) | 1 `StarletteDeprecationWarning` (`fastapi.testclient`). |
| **Frontend Vitest unit & component** | `Set-Location apps\web; npm.cmd test` | **3 files, 12 passed, 0 failed, 0 skipped** (`6.43s`) | `api-client.test.ts` (6), `app-shell.test.tsx` (2), `p1-auth-workspace.test.tsx` (4). 1 Vite CJS deprecation notice. |
| **TypeScript validation** | `Set-Location apps\web; npm.cmd run typecheck` | **Passed** (exit code `0`) | Zero errors. |
| **ESLint** | `Set-Location apps\web; npm.cmd run lint` | **Passed** (exit code `0`) | Zero errors/warnings. |
| **Next.js production build** | `Set-Location apps\web; npm.cmd run build` | **Passed** (exit code `0`) | Next.js `15.5.29`; `/`, `/_not-found`, `/register`, `/sign-in` compiled & prerendered. |
| **Alembic history** | `Set-Location apps\api; .\.venv\Scripts\python.exe -m alembic history` | **Passed** (exit code `0`) | `20261209_0001 -> 20261209_0002 (head)` |
| **Alembic offline PostgreSQL SQL** | `Set-Location apps\api; .\.venv\Scripts\python.exe -m alembic upgrade head --sql` | **Passed** (exit code `0`) | Generated PostgresqlImpl DDL for `users`, `organizations`, `organization_memberships`, `refresh_tokens`, `audit_events`. |

---

## 6. Deferred Infrastructure Verification

Supabase PostgreSQL has intentionally not been configured yet; the following are **deferred environment verification tasks** (not application defects):

1. **Live PostgreSQL connectivity:** Configure `DATABASE_URL` in `apps/api/.env` and verify `GET /api/v1/ready` returns `200 OK`.
2. **Online Alembic migration:** Execute `alembic upgrade head` against Supabase PostgreSQL and verify `20261209_0001` → `20261209_0002` DDL and constraints.
3. **PostgreSQL-specific concurrency verification:** Exercise concurrent refresh-token rotation, `SELECT ... FOR UPDATE` (`lock_organization_for_update`), and atomic failed-login increments across parallel PostgreSQL connections under `READ COMMITTED`.
4. **Database-level audit-table privilege restrictions:** Apply `REVOKE UPDATE, DELETE ON audit_events` (and/or append-only DB trigger) for the runtime application PostgreSQL role.
5. **PostgreSQL-specific FK & transaction behavior:** Verify native `UUID`, `TIMESTAMP WITH TIME ZONE`, `ON DELETE RESTRICT` (`organizations.owner_user_id`), and `ON DELETE CASCADE` behaviors on live PostgreSQL.

---

## 7. P2 Readiness Decision

### **CONDITIONAL GO**

P1.1 may be closed and **P2 — Universal CRM Foundation may begin**, supported by the following evidence:
- **Zero Critical** and **zero unresolved High** application-level security defects exist in the inspected codebase.
- All **36 backend tests**, **1 integration contract test**, **12 frontend tests**, `tsc`, `eslint`, `next build`, and Alembic offline PostgreSQL DDL checks pass cleanly without weakening security controls.
- Multi-tenant isolation (`TenantContext`, `get_active_tenant_context`, `TenantScopedRepository`), RBAC anti-escalation, custom FastAPI authentication (`DEC-004`), and Platform Super Admin isolation provide a sound foundation for P2 tenant-owned CRM entities.
- Remaining issues (`FIND-001` cross-origin Vercel ↔ Render cookie/CSRF transport, `FIND-002`–`FIND-006`, and the 5 deferred PostgreSQL infrastructure verifications) do not block building P2 backend CRM domain logic/APIs or same-origin local frontend integration, provided the preconditions below are tracked and closed before staging/production release.

---

## 8. P2 Preconditions & Pre-Production Gates

### Before Starting P2 CRM Tables (Recommended Hygiene)
1. **Use composite `(organization_id, id)` foreign keys** (enabled by `uq_organization_memberships_org_id` and analogous `(organization_id, id)` constraints on P2 CRM tables) so cross-tenant relationships are structurally impossible at the PostgreSQL layer as well as in `TenantScopedRepository`.
2. **Resolve `FIND-003`:** Move `lock_organization_for_update(tenant_ctx)` above `get_scoped_membership_by_id` in `OrganizationService.update_member` (can be applied alongside early P2 or P1.2 cleanup).

### Before Staging / Production Deployment (Mandatory Release Gates)
1. **Resolve `FIND-001` (Vercel ↔ Render Cross-Origin Auth):** Configure a Next.js same-origin rewrite/BFF proxy for `/api/v1/*` (or shared-site subdomains + readable CSRF delivery) so `HttpOnly` cookies and double-submit CSRF function across Vercel and Render.
2. **Execute all 5 Deferred Infrastructure Verifications** in Section 6 against live Supabase PostgreSQL (including `REVOKE UPDATE, DELETE ON audit_events` per `FIND-005`).
3. **Add Edge/Gateway Per-IP Rate Limiting** (`FIND-006`) in front of `/api/v1/auth/login` and `/api/v1/auth/register`.
