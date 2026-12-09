# MatriX — Project Progress Tracker

**Last Updated:** 2026-12-10  
**Current Baseline:** P0 + P1 + P1.1 + CRM Slices 1, 1A, 2, 2A, 2B, 2B.1, 2B.2, and 3 implemented and verified locally (`CONDITIONAL GO` for Slice 4)

---

## 1. Completed Milestones

| Phase / Slice | Scope Delivered | Key Migrations / Artifacts | Verification Status |
|---|---|---|---|
| **P0 — Engineering Foundation** | Next.js + TypeScript + Tailwind + shadcn/ui + Geist shell, FastAPI app factory, `/api/v1/health`, `/api/v1/ready`, structured JSON logging & error envelopes, SQLAlchemy/Alembic foundation | `20261209_0001`, [p0-foundation.md](file:///e:/Projects/MatriX/docs/architecture/p0-foundation.md) | Verified (backend + integration + frontend tests, `next build`) |
| **P1 & P1.1 — Identity, Auth & Multi-Tenancy** | Custom FastAPI auth (Argon2id, HS256 JWTs, SHA-256 rotating refresh tokens, family reuse revocation), HttpOnly cookies + CSRF + Origin checks, explicit Bearer transport, multi-tenant org switching, CLI-only Super Admin isolation, immutable ORM audit trail | `20261209_0002`, [p1-identity-multitenancy.md](file:///e:/Projects/MatriX/docs/architecture/p1-identity-multitenancy.md), [MatriX_P1.1_Final_Independent_Security_Audit.md](file:///e:/Projects/MatriX/docs/MatriX_P1.1_Final_Independent_Security_Audit.md) | Verified (`test_auth`, `test_security_hardening`, `test_tenant_isolation`, `test_organizations_rbac`) |
| **Slice 1 & 1A — Teams, Accounts, Contacts & Custom Fields** | Flat multi-team memberships with preserved removal history, case-insensitive team name uniqueness, Accounts, Contacts, historical `account_contacts` (single active pair + single active primary), reusable 12-type custom-field engine | `20261209_0003`, `20261209_0004`, [crm-slice1.md](file:///e:/Projects/MatriX/docs/architecture/crm-slice1.md) | Verified (`test_teams`, `test_crm_accounts_contacts`, `test_custom_fields`) |
| **Slice 2 & 2A — Leads & Composite FK Hardening** | Tenant-scoped Leads (`leads`), independent owner & team assignment, team/owner visibility scoping, Lead custom-field storage (`lead_id`), `ON DELETE NO ACTION` composite FK fix, active email partial unique index, `/leads` Next.js workspace | `20261209_0005`, `20261209_0006`, [crm-slice2.md](file:///e:/Projects/MatriX/docs/architecture/crm-slice2.md) | Verified (`test_leads`, `leads-workspace.test.tsx`, `test_api_web_contract`) |
| **Slice 2B, 2B.1 & 2B.2 — Roles & Duplicate Prevention** | `supervisor` (team-scoped read-only, fails closed on Accounts/Contacts) and `auditor` (org-wide read-only + redacted `/audit-events`), configurable tenant duplicate rules (`crm_duplicate_rules`), organization lock coordination | `20261209_0007`, [crm-slice2b.md](file:///e:/Projects/MatriX/docs/architecture/crm-slice2b.md) | Verified (`test_leads`, `test_duplicate_rule_concurrency`, `test_organizations_rbac`) |
| **Slice 3 — Configurable Pipelines & Opportunities** | Configurable `pipelines` & ordered `pipeline_stages`, `Standard Pipeline` default seed, Opportunities (`opportunities`) with `Numeric(18,4)` money, Account/Contact/optional non-converting Lead links, Opportunity custom fields (`opportunity_id`), atomic stage transition validation + history, `/pipelines` and `/opportunities` workspaces | `20261210_0008`, [crm-slice3.md](file:///e:/Projects/MatriX/docs/architecture/crm-slice3.md) | Verified (`test_pipelines`, `test_opportunities`, `opportunities-workspace.test.tsx`) |

---

## 2. Latest Verification Snapshot (2026-12-10)

- **Backend (`apps/api`):** `65 passed, 1 warning` across all 14 test modules (in-memory SQLite with `PRAGMA foreign_keys=ON`).
- **Cross-Surface Integration (`tests/integration`):** `2 passed, 1 warning`.
- **Frontend (`apps/web`):** `5 test files / 20 tests passed` (Vitest), `tsc --noEmit` (exit 0), `eslint .` (exit 0), `next build` (`9/9` static routes built cleanly).
- **Alembic Migrations:** Linear chain `20261209_0001` → `20261210_0008 (head)`; offline PostgreSQL `upgrade head --sql` (567 lines) and `downgrade 20261210_0008:20261209_0007 --sql` (70 lines) succeeded.
- **Live Supabase PostgreSQL:** Deferred (no `DATABASE_URL` configured in local environment).

---

## 3. Open Remediation Items & Deferred Scope (Before / Alongside Slice 4)

From the **Cross-Slice Regression & Architecture Review** (**CONDITIONAL GO**, 0 Critical / 0 High findings):

1. **Medium — RBAC / Policy Alignments:**
   - Align `CrmService` (`Accounts`/`Contacts`) `owner_membership_id` assignment with `Permission.CRM_ASSIGN`.
   - Align `Employee` (`!CRM_ASSIGN`) self-team `assigned_team_id` behavior between `LeadService` (allowed for own active teams) and `OpportunityService` (currently denied).
2. **Medium — Concurrency & Lifecycle Hardening:**
   - Acquire `lock_organization_for_update` in `TeamService.add_member` and `TeamService.update_team`.
   - Join `UserModel.is_active` in `count_active_owners`, `get_active_owner_excluding`, and `get_active_member_ids_in_teams`.
   - Add explicit `try ... except: rollback(); raise` around `CrmService` custom-field writes.
   - Move `Standard Pipeline` default seeding to `OrganizationService.create_organization` (keep idempotent fallback) so `GET /api/v1/pipelines` does not emit write audit events under read-only roles.
3. **Medium / Low — Frontend & PostgreSQL Runtime Gaps:**
   - Add `supervisor` and `auditor` options to `OrganizationWorkspace` member-add role selector; update stale P0 footer text in `AppShell`.
   - Run `alembic upgrade head` and `READ COMMITTED` concurrency smoke verification when live staging PostgreSQL credentials are authorized.
4. **Deferred Features (Not Started):**
   - **Slice 4:** Activities, Tasks, customer timeline aggregation.
   - **Later Phases:** Lead conversion, Teams/Accounts/Contacts/Custom-Fields/Duplicate-Rules/Audit UI screens, Android employee app, Gemini call intelligence/audio ingestion, Brevo email, Razorpay billing, background job worker.
