# MatriX — CRM Slice 2: Lead Management

This document records the backend schema, visibility/RBAC rules, custom-field `lead_id` target integration, API endpoints, and Next.js frontend screens implemented in **CRM Slice 2 (Lead Management)**.

## 1. Scope & Product Boundaries Preserved

- Implements tenant-scoped Leads (`leads`) strictly separate from Opportunities/Pipelines.
- **Explicitly excluded:** Lead conversion, Opportunities, Pipelines, Activities, Tasks, AI call analysis, recording ingestion, and Android screens.
- Preserves independent `owner_membership_id` and `assigned_team_id` (no departments or reporting hierarchy).

## 2. Database Schema & Migration

- Authoritative Alembic revisions:
  - `backend/migrations/versions/20261209_0005_slice2_leads_and_lead_custom_fields.py` (`down_revision = "20261209_0004"`).
  - `backend/migrations/versions/20261209_0006_slice2a_fk_ondelete_and_lead_email_unique.py` (`down_revision = "20261209_0005"`) — converts composite `(organization_id, owner_membership_id / assigned_team_id)` FKs from `ON DELETE SET NULL` to `ON DELETE NO ACTION` so deleting a referenced team/membership cannot attempt to null `NOT NULL organization_id`, and adds `ix_leads_org_active_email`.
- **`leads`**:
  - PK `id`, `organization_id` FK → `organizations.id (CASCADE)`, `uq_leads_org_id (organization_id, id)`.
  - Contact/business fields: `first_name`, `last_name`, `display_name`, `company_name`, `email`, `phone`, `alternate_phone`, `website`, `industry`, `source`, `lead_status` (`new` | `contacted` | `qualified` | `unqualified` | `disqualified`), `description`.
  - Baseline duplicate guard: tenant-scoped partial unique index `ix_leads_org_active_email` on `(organization_id, email) WHERE email IS NOT NULL AND status = 'active'`.
  - Independent assignments: composite FK `fk_leads_org_owner_membership` → `organization_memberships (organization_id, id) (NO ACTION)` and composite FK `fk_leads_org_assigned_team` → `teams (organization_id, id) (NO ACTION)`.
  - Lifecycle/provenance: `status` (`active` | `archived`), `archived_at`, `created_by_user_id`, `created_at`, `updated_at`.
- **`custom_field_values` extension**:
  - Added nullable `lead_id` column, composite FK `fk_cfv_org_lead` → `leads (organization_id, id) (CASCADE)`, partial unique index `ix_cfv_unique_lead`, and updated `CheckConstraint` `ck_custom_field_values_ck_cfv_exactly_one_target` enforcing `account`, `contact`, and `lead` exclusivity. `opportunity` custom-field value storage remains deferred until Slice 3.

## 3. Permissions & Visibility Scope

Defined in `backend/platform/authorization/permissions.py`:

| Role | Scope & Assignment Capabilities |
|---|---|
| `owner`, `admin` | Organization-wide visibility (`crm.scope.org`), can read/write/assign/archive any Lead in the tenant (`crm.records.read`, `crm.records.write`, `crm.records.assign`, `crm.records.archive`). |
| `manager` | Team-scoped visibility (`crm.scope.team`): sees and manages Leads owned by self, assigned to Manager's active teams (`teams.status = 'active'` and `team_memberships.status = 'active'`), or owned by active members of those teams. Can assign/reassign Leads only within their active team scope; denied access (`403` + `crm.lead.access.denied` audit event) outside team scope. |
| `employee` | Self-scoped + unassigned team queue: sees and updates Leads owned by self or unassigned (`owner_membership_id IS NULL`) within active teams where the Employee holds an active `team_memberships` row. Lacks `crm.records.assign` and `crm.records.archive`. |

## 4. API Endpoints (`/api/v1/leads`)

- `POST /api/v1/leads` — Create Lead with optional typed `custom_fields`, owner/team validation, and `crm.lead.created` audit event.
- `GET /api/v1/leads` — Scope-filtered paginated list (`status`, `lead_status`, `source`, `owner_membership_id`, `assigned_team_id`, `search`, `limit`, `offset`).
- `GET /api/v1/leads/{lead_id}` — Scoped Lead detail including active and archived historical custom fields.
- `PATCH /api/v1/leads/{lead_id}` — Scoped Lead update with lifecycle validation and old/new owner, team, and status audit tracking (`crm.lead.updated`).
- `POST /api/v1/leads/{lead_id}/archive` — Scoped Lead archival (`crm.records.archive`) preserving custom-field and audit history (`crm.lead.archived`).
- `GET /api/v1/leads/{lead_id}/history` — Scoped immutable audit history for the Lead (`owner`, `assigned_team`, and lifecycle changes).

## 5. Next.js Frontend Screens (`apps/web`)

- Route `/leads` ([page.tsx](file:///e:/Projects/MatriX/apps/web/src/app/leads/page.tsx)) and components [lead-workspace.tsx](file:///e:/Projects/MatriX/apps/web/src/features/leads/lead-workspace.tsx) + [dynamic-custom-fields.tsx](file:///e:/Projects/MatriX/apps/web/src/features/leads/dynamic-custom-fields.tsx).
- Provides Lead list with search, filters, and pagination; Create & Edit Lead forms; owner & team selectors; dynamic typed rendering for all 12 custom-field types; Lead detail view with historical custom fields & audit history; and confirmed Lead archival.
