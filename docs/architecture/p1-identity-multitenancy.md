# MatriX — P1 Identity & Multi-Tenant Foundation

**Phase:** P1 (Identity, Custom Auth, Organizations, RBAC, Super Admin Boundary, Tenant Isolation)  
**Aligned Specifications:** [MatriX_SRS_v1.1_Consolidated_Final.md](../MatriX_SRS_v1.1_Consolidated_Final.md) (v1.2), [p0-foundation.md](p0-foundation.md)

---

## 1. Architecture Summary

- **Custom FastAPI Authentication (`DEC-004`):** Implemented natively in FastAPI + `backend/modules/identity_access/` (never Supabase Auth). Uses Argon2id password hashing (`argon2-cffi`), short-lived HS256 JWT access tokens (`PyJWT`), and opaque 48-byte rotating refresh tokens stored only as SHA-256 digests (`refresh_tokens.token_hash`).
- **Transport & CSRF Protection:**
  - Web browser sessions use `HttpOnly; SameSite=Lax` cookies (`matrix_access_token`, `matrix_refresh_token`) paired with a readable `matrix_csrf_token` cookie and `X-CSRF-Token` header + `Origin` validation on state-changing requests. Browser responses **never** expose raw `access_token` or `refresh_token` in JSON bodies.
  - Non-browser/API/mobile clients may authenticate with `Authorization: Bearer <access_token>`, opt into JSON token delivery via `X-Auth-Transport: bearer` (when no browser `Origin`/`Referer` header is present), and rotate via `POST /api/v1/auth/refresh`.
  - Every JWT access token carries `sid` (the refresh-token `family_id`) and is checked against active session families, so logout and refresh-token reuse immediately invalidate active access tokens (`401 TOKEN_REVOKED`).
- **Multi-Tenant Organizations & Memberships:** Users are global identities and may hold memberships across zero or more organizations. Creating an organization atomically creates the organization and initial `owner` membership in a single transaction.
- **RBAC & Platform Super Admin Separation:**
  - Centralized permissions in `backend/platform/authorization/permissions.py`: `owner`, `admin`, `manager`, `employee` (`org.read`, `org.update`, `org.members.read`, `org.members.manage`, `org.audit.read`).
  - Privilege escalation is prevented (`admin` cannot assign or modify `owner`); the last active `owner` cannot be demoted or deactivated.
  - `is_platform_super_admin` is strictly separated from tenant roles and provisioned only via CLI (`backend/modules/identity_access/cli/provision_super_admin.py`).
- **Fail-Closed Tenant Isolation:** `get_active_tenant_context` validates path, `X-Organization-ID` header, and JWT context against active `organization_memberships` and active `organizations`, and `TenantScopedRepository` fails closed when `TenantContext` is absent.

---

## 2. Database Schema (Alembic Revision `20261209_0002`)

- `users`: global identity, Argon2id `password_hash`, `is_active`, `is_platform_super_admin`, `failed_login_attempts`, `locked_until`.
- `organizations`: tenant workspace (`id`, `name`, `slug`, `industry_key`, `status`, `owner_user_id`).
- `organization_memberships`: `(organization_id, user_id)` unique, `(organization_id, id)` composite unique, `role_code`, `status`.
- `refresh_tokens`: `user_id`, `family_id`, `token_hash` (SHA-256 unique), `active_organization_id`, `expires_at`, `revoked_at`, `replaced_by_token_id`.
- `audit_events`: append-only security/auth/membership/isolation events with `correlation_id`.

---

## 3. P1 API Endpoints (`/api/v1`)

| Method & Path | Auth / Scope | Purpose |
|---|---|---|
| `POST /api/v1/auth/register` | Public (Origin-checked) | Register global user identity (never auto-joins an existing org) |
| `POST /api/v1/auth/login` | Public (Origin-checked, lockout-protected) | Authenticate user, issue access + rotating refresh tokens & cookies |
| `POST /api/v1/auth/refresh` | Refresh token + CSRF (if cookie) | Rotate refresh token and detect family reuse |
| `POST /api/v1/auth/logout` | Optional token + CSRF (if cookie) | Revoke token family and clear cookies |
| `GET /api/v1/users/me` | Authenticated | Return user profile, active org context, memberships, and permissions |
| `POST /api/v1/organizations` | Authenticated | Create organization + initial `owner` membership atomically |
| `GET /api/v1/organizations` | Authenticated | List active organizations for caller |
| `POST /api/v1/organizations/switch` | Authenticated + active member | Validate membership and switch active org context |
| `GET /api/v1/organizations/{organization_id}` | `org.read` (tenant-scoped) | Read organization profile |
| `PATCH /api/v1/organizations/{organization_id}` | `org.update` (`owner`/`admin`) | Update organization profile / `industry_key` |
| `GET /api/v1/organizations/{organization_id}/members` | `org.members.read` | List organization members |
| `POST /api/v1/organizations/{organization_id}/members` | `org.members.manage` (`owner`/`admin`) | Add existing registered user to organization |
| `PATCH /api/v1/organizations/{organization_id}/members/{membership_id}` | `org.members.manage` (`owner`/`admin`) | Update member role/status (last-owner protected) |
| `GET /api/v1/platform/overview` | `require_platform_super_admin` | Restricted non-content platform counts |

---

## 4. Additional Environment Variables (Placeholders Only)

| Variable | Default / Placeholder | Purpose |
|---|---|---|
| `JWT_SECRET_KEY` | **Required** (`REPLACE_WITH_...`, ≥ 32 chars) | HS256 JWT signing secret |
| `JWT_ALGORITHM` / `JWT_ISSUER` / `JWT_AUDIENCE` | `HS256` / `matrix-api` / `matrix-clients` | Token validation claims |
| `ACCESS_TOKEN_EXPIRE_MINUTES` / `REFRESH_TOKEN_EXPIRE_DAYS` | `15` / `7` | Token lifetimes |
| `AUTH_MAX_LOGIN_ATTEMPTS` / `AUTH_LOCKOUT_MINUTES` | `5` / `15` | Brute-force lockout threshold & duration |
| `AUTH_COOKIE_SECURE` / `AUTH_COOKIE_SAMESITE` | `false` (`true` in staging/prod) / `lax` | Cookie security flags |

---

## 5. Secure Platform Super Admin Provisioning

```powershell
# Prompt securely for password (min 12 chars) after setting apps\api\.env
.\apps\api\.venv\Scripts\python.exe -m backend.modules.identity_access.cli.provision_super_admin `
  --email admin@matrix.internal --full-name "Platform Operator"
```

---

## 6. Deferred Flows & Known Limitations

- **Deferred (`DEC-004` / P1 scope):** Email verification, password reset, OTP, MFA, and email invitations (Brevo workflows are out of scope in P1).
- **Concurrency & Rate-Limiting Note:** Per-account login lockout (`users.failed_login_attempts`, `users.locked_until`), refresh-token rotation (`claim_for_rotation`), and PostgreSQL owner-transfer locking (`SELECT ... FOR UPDATE`) are persisted/atomic in PostgreSQL across instances; distributed per-IP edge/gateway rate limiting should be added before public scale-up.
- **Audit Immutability Note:** ORM `before_update`/`before_delete` hooks block mutation/deletion through SQLAlchemy; true database-level immutability in Supabase PostgreSQL also requires revoking `UPDATE`/`DELETE` privileges on `audit_events` for the application DB role.
- **Live Supabase PostgreSQL:** Remains **BLOCKED** until owner supplies `DATABASE_URL` in `apps/api/.env` and executes `alembic upgrade head`. Automated P1 tests run against isolated in-memory SQLite (`PRAGMA foreign_keys=ON`), while Alembic offline SQL generation validates PostgreSQL DDL.
