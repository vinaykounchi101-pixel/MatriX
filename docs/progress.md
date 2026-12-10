# MatriX — Project Progress Tracker

- **Last Updated:** 2026-12-11 (Supabase Initialization Documentation Checkpoint)
- **Current Baseline:** P0 + P1 + P1.1 + CRM Slices 1–3 + Supabase PostgreSQL Hardening, Migration `0009`, and Initial Development/Staging Supabase Database Initialization (`20261210_0009`, recorded from reported execution evidence; `CONDITIONAL GO` for Slice 4)

---

## 1. Completed Milestones

| Phase / Slice | Scope Delivered | Key Migrations / Artifacts | Verification Status |
|---|---|---|---|
| **P0 — Engineering Foundation** | Next.js + TypeScript + Tailwind + shadcn/ui + Geist shell, FastAPI app factory, `/api/v1/health`, `/api/v1/ready`, structured JSON logging & error envelopes, SQLAlchemy/Alembic foundation | `20261209_0001`, [p0-foundation.md](file:///e:/Projects/MatriX/docs/architecture/p0-foundation.md) | Verified (backend + integration + frontend tests, `next build`) |
| **P1 & P1.1 — Identity, Auth & Multi-Tenancy** | Custom FastAPI auth (Argon2id, HS256 JWTs, SHA-256 rotating refresh tokens, family reuse revocation), HttpOnly cookies + CSRF + Origin checks, explicit Bearer transport, multi-tenant org switching, CLI-only Super Admin isolation, immutable ORM audit trail | `20261209_0002`, [p1-identity-multitenancy.md](file:///e:/Projects/MatriX/docs/architecture/p1-identity-multitenancy.md), [MatriX_P1.1_Final_Independent_Security_Audit.md](file:///e:/Projects/MatriX/MatriX_P1.1_Final_Independent_Security_Audit.md) | Verified (`test_auth`, `test_security_hardening`, `test_tenant_isolation`, `test_organizations_rbac`) |
| **Slice 1 & 1A — Teams, Accounts, Contacts & Custom Fields** | Flat multi-team memberships with preserved removal history, case-insensitive team name uniqueness, Accounts, Contacts, historical `account_contacts` (single active pair + single active primary), reusable 12-type custom-field engine | `20261209_0003`, `20261209_0004`, [crm-slice1.md](file:///e:/Projects/MatriX/docs/architecture/crm-slice1.md) | Verified (`test_teams`, `test_crm_accounts_contacts`, `test_custom_fields`) |
| **Slice 2 & 2A — Leads & Composite FK Hardening** | Tenant-scoped Leads (`leads`), independent owner & team assignment, team/owner visibility scoping, Lead custom-field storage (`lead_id`), `ON DELETE NO ACTION` composite FK fix, active email partial unique index, `/leads` Next.js workspace | `20261209_0005`, `20261209_0006`, [crm-slice2.md](file:///e:/Projects/MatriX/docs/architecture/crm-slice2.md) | Verified (`test_leads`, `leads-workspace.test.tsx`, `test_api_web_contract`) |
| **Slice 2B, 2B.1 & 2B.2 — Roles & Duplicate Prevention** | `supervisor` (team-scoped read-only, fails closed on Accounts/Contacts) and `auditor` (org-wide read-only + redacted `/audit-events`), configurable tenant duplicate rules (`crm_duplicate_rules`), organization lock coordination | `20261209_0007`, [crm-slice2b.md](file:///e:/Projects/MatriX/docs/architecture/crm-slice2b.md) | Verified (`test_leads`, `test_duplicate_rule_concurrency`, `test_organizations_rbac`) |
| **Slice 3 — Configurable Pipelines & Opportunities** | Configurable `pipelines` & ordered `pipeline_stages`, `Standard Pipeline` default seed, Opportunities (`opportunities`) with `Numeric(18,4)` money, Account/Contact/optional non-converting Lead links, Opportunity custom fields (`opportunity_id`), atomic stage transition validation + history, `/pipelines` and `/opportunities` workspaces | `20261210_0008`, [crm-slice3.md](file:///e:/Projects/MatriX/docs/architecture/crm-slice3.md) | Verified (`test_pipelines`, `test_opportunities`, `opportunities-workspace.test.tsx`) |
| **Repo Audit, Supabase Hardening & Migration 0009 Design** | Repo-wide status assessment, Supabase PG 17.12 live read-only connection & TLS verification (`sslmode=require`, `postgresql+psycopg`, centralized `env.py` loading `Settings`, `pool_recycle=1800`, secret-safe `from None` config errors), Supabase security preflight, and Migration `20261210_0009` (global + `public` default ACL revocation, `REVOKE ALL` for `PUBLIC`/`anon`/`authenticated`/`service_role`, deny-by-default RLS across 17 tables + `alembic_version`, `audit_events` PostgreSQL append-only triggers) | `20261210_0009`, [MATRIX_CURRENT_PROJECT_STATUS_ASSESSMENT.md](file:///e:/Projects/MatriX/docs/reports/MATRIX_CURRENT_PROJECT_STATUS_ASSESSMENT.md), [MATRIX_SUPABASE_POSTGRESQL_INTEGRATION_AUDIT.md](file:///e:/Projects/MatriX/docs/reports/MATRIX_SUPABASE_POSTGRESQL_INTEGRATION_AUDIT.md), [MATRIX_SUPABASE_SECURITY_PREFLIGHT.md](file:///e:/Projects/MatriX/docs/reports/MATRIX_SUPABASE_SECURITY_PREFLIGHT.md), [MATRIX_MIGRATION_0009_SECURITY_DESIGN_REVIEW.md](file:///e:/Projects/MatriX/docs/reports/MATRIX_MIGRATION_0009_SECURITY_DESIGN_REVIEW.md), [MATRIX_MIGRATION_0009_FINAL_SECURITY_IMPACT_REVIEW.md](file:///e:/Projects/MatriX/docs/reports/MATRIX_MIGRATION_0009_FINAL_SECURITY_IMPACT_REVIEW.md) | Verified offline (`81 passed` backend pytest, `2 passed` integration pytest, offline `535`-line upgrade & `185`-line downgrade SQL); pre-execution read-only connectivity verified (`0` public tables prior to authorized upgrade) |
| **Initial Supabase Dev/Staging DB Initialization** | Authorized initial `alembic upgrade head` execution (`20261209_0001` → `20261210_0009`) against the separate development/staging Supabase PostgreSQL (`17.12`) integration database, plus post-migration RLS, privilege, default-ACL, audit-trigger, and API health/readiness checks | `20261209_0001`–`20261210_0009`, [MATRIX_SUPABASE_INITIAL_MIGRATION_EXECUTION.md](file:///e:/Projects/MatriX/docs/reports/MATRIX_SUPABASE_INITIAL_MIGRATION_EXECUTION.md) | Completed per **reported execution evidence** (`alembic current` = `20261210_0009`, `18/18` RLS tables, zero API-role grants, rollback-only `UPDATE`/`DELETE`/`TRUNCATE` audit trigger rejection, `/health` & `/ready` HTTP `200`) |

---

## 2. Latest Verification Snapshot

- **Backend (`apps/api`):** `81 passed, 0 failed` across 14 test modules (in-memory SQLite + offline Alembic SQL & config/TLS tests, verified in prior milestone).
- **Cross-Surface Integration (`tests/integration`):** `2 passed, 0 failed` (verified in prior milestone).
- **Frontend (`apps/web`):** `5 test files / 20 tests passed` (Vitest), `tsc --noEmit` (exit 0), `eslint .` (exit 0), `next build` (`9/9` static routes built cleanly, verified in prior milestone).
- **Alembic Migrations:** Linear chain `20261209_0001` → `20261210_0009 (head)`; offline PostgreSQL `upgrade head --sql` (`535` lines) and `downgrade 20261210_0009:base --sql` (`185` lines) verified in prior milestone.
- **Live Development/Staging Supabase PostgreSQL (Reported Execution Evidence):**
  - Target confirmed non-production (`APP_ENV=development`, PostgreSQL `17.12`, `postgresql+psycopg`, `sslmode=require`).
  - `alembic upgrade head` exited `0` applying revisions `20261209_0001` through `20261210_0009`; `alembic current` reported `20261210_0009` (`18/18` `public` tables with `rowsecurity=True`).
  - Reported zero direct table or routine grants for `PUBLIC`, `anon`, `authenticated`, or `service_role`; global and `public` default ACLs matched [MATRIX_MIGRATION_0009_FINAL_SECURITY_IMPACT_REVIEW.md](file:///e:/Projects/MatriX/docs/reports/MATRIX_MIGRATION_0009_FINAL_SECURITY_IMPACT_REVIEW.md).
  - Rollback-only `audit_events` `UPDATE`, `DELETE`, and `TRUNCATE` tests were rejected by `trg_audit_events_prevent_update_delete` / `trg_audit_events_prevent_truncate` (`audit_events` count remained `0` post-rollback).
  - FastAPI `GET /api/v1/health` and `GET /api/v1/ready` returned HTTP `200` (`database: connected`).

---

## 3. Completed vs. Outstanding Work

### Completed
- **P0, P1, P1.1, and CRM Slices 1–3** implemented and offline-verified (`apps/api`, `backend/`, `apps/web`).
- **Supabase PostgreSQL configuration hardening & Migration `0009` security lockdown** implemented and offline-verified.
- **Live development/staging Supabase database initialization milestone completed** (revisions `0001`–`0009` applied and post-migration checks passed per reported execution evidence).

### Outstanding
1. **Pre-Slice-4 Security & Correctness Backlog ([MATRIX_CURRENT_PROJECT_STATUS_ASSESSMENT.md](file:///e:/Projects/MatriX/docs/reports/MATRIX_CURRENT_PROJECT_STATUS_ASSESSMENT.md)):**
   - Resolve `FIND-001` (cross-origin browser `document.cookie` CSRF mismatch across separate origins), `FIND-002` (redundant org switch on create), `FIND-003` (`update_member` lock ordering), `FIND-004` (`/users/me` header behavior), `FIND-006` (per-IP rate limiting), and `Settings` `SameSite=None` staging/prod guard ([settings.py](file:///e:/Projects/MatriX/apps/api/src/config/settings.py#L114-L121)).
   - Align `CrmService` `CRM_ASSIGN` permission check and explicit rollback around custom fields; align Employee `assigned_team_id` behavior between `LeadService` and `OpportunityService`; acquire `lock_organization_for_update` in `TeamService.add_member`/`update_team`; join `UserModel.is_active` in owner/team queries; move `Standard Pipeline` seed out of `GET /api/v1/pipelines`.
2. **Database, Runtime Role & Pre-Production Operational Controls (`FIND-IMP-01`..`04`):**
   - Separate a dedicated DDL `matrix_migrator` role from a least-privilege `matrix_runtime` role (without `BYPASSRLS`) before production deployment (`FIND-IMP-03`), because FastAPI currently connects as `postgres` (`BYPASSRLS`).
   - Provision a separate production Supabase project/database when ready (never reuse dev/staging credentials or databases in production).
   - Document/grant explicit `EXECUTE` privileges if future functions/extensions are installed into `postgres`-owned `extensions` (`FIND-IMP-01`), keep user/org lifecycles soft-deactivated to respect `audit_events` immutability (`FIND-IMP-02`), and snapshot `pg_default_acl` / `relacl` before future manual ACL changes (`FIND-IMP-04`).
   - Execute live PostgreSQL integration and concurrency test coverage against the initialized dev/staging database.
3. **Web CRM Parity & Deferred Feature Scope:**
   - Missing Web UI pages for Accounts, Contacts, Teams, Custom-Field Definitions, Duplicate Rules, and Audit Viewer (`OrganizationWorkspace` member-add `<Select>` also omits `supervisor` & `auditor`).
   - **Slice 4:** Activities & Tasks.
   - **Later Phases:** Unified search, Lead conversion (deferred), Android employee app, Supabase Storage recording pipeline, Gemini call intelligence, Brevo email, Razorpay billing, background worker queue, Recharts/animation dashboards.
