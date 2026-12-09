# MatriX — CRM Slice 2B: Approved Role Permissions & Configurable Duplicate Prevention

This document records the backend authorization additions, redacted organization audit endpoint, and configurable CRM duplicate-prevention implementation (**CRM-014 P0**) completed in **Slice 2B**.

## 1. Scope & Strict Boundaries

- Implements `supervisor` and `auditor` role definitions, scoped organization audit retrieval, and tenant-configurable duplicate-prevention rules for Leads, Contacts, and Accounts.
- **Explicitly excluded (Slice 3 / later phases):** Configurable pipelines, Opportunities, Lead conversion, Activities, Tasks, reporting/analytics subsystem (`ANA-*`), duplicate review/merge (`CRM-015`), fuzzy/AI matching, call recording/AI intelligence, and Android features.

## 2. Role Permissions & Data-Scope Matrix

Canonical roles in `backend/platform/authorization/permissions.py`: `owner`, `admin`, `manager`, `supervisor`, `auditor`, `employee`. Unknown role codes return `frozenset()` and are rejected (`422`) on membership assignment.

| Role Code | Granted Permissions | Visibility & Boundary Rules |
|---|---|---|
| `owner` / `admin` | Full org, team, CRM CRUD/assign/archive, custom-field management, `org.audit.read`, `crm.duplicate_rules.read`, `crm.duplicate_rules.manage` | Organization-wide scope (`crm.scope.org`). Owner transfer/modification rules remain enforced by `_ROLE_RANK`. |
| `manager` | `org.read`, `org.teams.read`, `crm.records.read`, `crm.records.write`, `crm.records.assign`, `crm.scope.team`, `crm.fields.read` | Active team scope (`crm.scope.team`). Cannot access audit logs, duplicate-rule config, or CRM archive. |
| `supervisor` | `org.read`, `org.teams.read`, `crm.records.read`, `crm.scope.team`, `crm.fields.read` | **Team-scoped read-only.** Sees Leads assigned to active teams where Supervisor holds an active `team_memberships` row (or unrouted Leads `assigned_team_id IS NULL` owned by active members of those active teams), including team-queue unassigned Leads inside those active teams; never sees globally unassigned Leads or Leads assigned to another team. Fails closed when holding zero active teams, when removed from a team, or when a team is deactivated. **Accounts, Contacts, Account–Contact relationships, and Account/Contact custom-field reads fail closed (`403`)** because no team-scoping column exists on Accounts/Contacts. Cannot create, update, assign, archive, configure duplicate rules, or view org audit logs. |
| `auditor` | `org.read`, `org.teams.read`, `org.audit.read`, `crm.records.read`, `crm.scope.org`, `crm.scope.team`, `crm.fields.read` | **Organization-wide read-only + redacted org audit read.** Can read permitted Leads, Contacts, Accounts, active/historical custom fields, and `GET /api/v1/organizations/{organization_id}/audit-events`. Cannot mutate CRM/teams/org, configure duplicate rules, export data, or access raw recordings/transcripts. Report-read endpoints remain pending the future reporting subsystem (`ANA-*`). |
| `employee` | `org.read`, `org.teams.read`, `crm.records.read`, `crm.records.write`, `crm.scope.team`, `crm.fields.read` | Own Leads + unassigned team-queue Leads within active assigned teams. Cannot assign, archive, view org audit logs, or configure duplicate rules. |

## 3. Redacted Organization Audit-Log Endpoint

- `GET /api/v1/organizations/{organization_id}/audit-events`
  - Guarded by `require_permission(Permission.ORG_AUDIT_READ)` (`owner`, `admin`, `auditor`).
  - Supports `event_type`, `target_type`, `limit` (`1..200`), and `offset`.
  - Queries strictly within `tenant_context.organization_id` and re-applies `_redact_mapping` to `metadata` so sensitive fields remain excluded.

## 4. Configurable Duplicate Prevention (CRM-014 P0)

### Database Schema & Migration (`20261209_0007`)

- Revision `backend/migrations/versions/20261209_0007_slice2b_duplicate_rules.py` (`down_revision = "20261209_0006"`):
  - Creates `crm_duplicate_rules` (`id`, `organization_id` FK `CASCADE`, `entity_type`, `match_field`, `is_enabled`, `created_at`, `updated_at`, unique constraint `uq_crm_dup_rules_org_entity_field`).
  - Adds indexed canonical match columns: `accounts.normalized_name` (`ix_accounts_org_norm_name`), `contacts.normalized_phone` (`ix_contacts_org_norm_phone`), `leads.normalized_phone` (`ix_leads_org_norm_phone`), complementing existing partial active email unique indexes on `contacts` and `leads`.
  - PostgreSQL migration step backfills normalized values for pre-existing rows via `regexp_replace`.

### Default Catalog & Allowlist

| Entity | Match Field | Default Enabled | Mandatory Baseline | Canonical Normalization |
|---|---|---|---|---|
| `lead` | `email` | `true` | `true` (cannot disable) | `strip().lower()` (`NULL` if empty) |
| `lead` | `phone` | `false` | `false` | Digits-only (`normalize_phone_for_dedup`, `NULL` if empty) |
| `contact` | `email` | `true` | `true` (cannot disable) | `strip().lower()` (`NULL` if empty) |
| `contact` | `phone` | `false` | `false` | Digits-only (`normalize_phone_for_dedup`, `NULL` if empty) |
| `account` | `name` | `false` | `false` | Whitespace-collapsed lowercase (`" ".join(raw.strip().lower().split())`) |

### API Endpoints & Runtime Enforcement

- `GET /api/v1/organizations/{organization_id}/duplicate-rules` (`Permission.CRM_DUPLICATE_RULES_READ` — Owner/Admin only) returns effective rules with safe defaults for organizations without stored overrides.
- `PATCH /api/v1/organizations/{organization_id}/duplicate-rules` (`Permission.CRM_DUPLICATE_RULES_MANAGE` — Owner/Admin only, cookie + CSRF + Origin protected) validates rules against `DUPLICATE_RULE_CATALOG`, rejects disabling mandatory baseline email rules (`422`), rejects unknown criteria (`422`), serializes updates under organization row lock, and emits `crm.duplicate_rule.updated`.
- Runtime enforcement on `create_*` and `update_*`:
  - Only active records block new active records; archived records never block active creations or updates.
  - Updates exclude the current record (`exclude_id`) and evaluate a duplicate rule only when the normalized matching value actually changes (so pre-existing records do not block unrelated edits after a rule is enabled).
  - Under PostgreSQL `READ COMMITTED`, `create_*` and duplicate-sensitive `update_*` paths acquire `lock_organization_for_update` (`SELECT ... FROM organizations WHERE id = :org_id FOR UPDATE`) **before** reading target rows, reading `crm_duplicate_rules`, and checking active duplicates, alongside DB partial unique indexes on `email` (`ix_leads_org_active_email`, `ix_contacts_org_active_email`). SQLite test suites do not enforce `FOR UPDATE` locks and simulate row-lock serialization for test coverage.
  - Detected duplicates never silently merge; they fail with HTTP `409 Conflict`, `error.code = "DUPLICATE_RECORD"`, and `error.details = {"entity_type": ..., "match_field": ...}`.
