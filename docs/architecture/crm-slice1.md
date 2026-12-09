# MatriX — CRM Foundation Implementation (Slice 1)

This document records the implemented backend foundation, schema design, RBAC permissions, API contracts, and frontend integration contract for **CRM Foundation Slice 1** (`teams`, `team_memberships`, `accounts`, `contacts`, `account_contacts`, `custom_field_definitions`, and `custom_field_values`).

## 1. Scope Implemented

1. **Teams (`backend/modules/organization/`)**
   - Tenant-scoped flat teams (`teams`) and historical team memberships (`team_memberships`).
   - Users can belong to multiple teams concurrently; membership removal preserves historical rows (`status = 'removed'`, `removed_at`) and permits re-assignment later.
   - Assignment enforces same-tenant `organization_memberships` (`status = 'active'`) and `teams.status = 'active'`.
   - No departments or reporting hierarchy in Slice 1.

2. **Accounts (`backend/modules/crm/`)**
   - Tenant-scoped Accounts supporting `name`, `account_type`, `entity_type` (`person` | `organization`), `industry`, `website`, `email`, `phone`, `description`, `billing_address`, `shipping_address`, independent `owner_membership_id`, `status` (`active` | `archived`), and typed custom fields.

3. **Contacts (`backend/modules/crm/`)**
   - Tenant-scoped Contacts supporting `first_name`, `last_name`, `display_name`, `email`, `phone`, `alternate_phone`, `description`, independent `owner_membership_id`, `status` (`active` | `archived`), and typed custom fields.
   - Email uniqueness (`ix_contacts_org_active_email`) is scoped strictly to `(organization_id, email)` for active non-null emails; `email` and `phone` are never globally unique across tenants.

4. **Account–Contact Relationships (`account_contacts`)**
   - Many-to-many join model carrying `job_title`, `department`, `relationship_type`, `is_primary`, `start_date`, `end_date`, and `status` (`active` | `ended`).
   - Database constraints enforce at most one active link per `(organization_id, account_id, contact_id)` (`ix_account_contacts_active_pair`) and at most one active primary contact per Account (`ix_account_contacts_active_primary`).
   - Ending a relationship preserves history (`status = 'ended'`, `end_date`) and allows creating a new relationship later. Archiving an Account or Contact preserves all relationship history.

5. **Reusable Custom-Field Engine (`backend/modules/crm/`)**
   - **Definition Management:** Supports schema definitions (`custom_field_definitions`) for `lead`, `account`, `contact`, and `opportunity`.
   - **Value Persistence (Slice 1 vs Upcoming Slices):** Currently supports value persistence (`custom_field_values`) for `account` and `contact` only (`_TARGET_COLUMN_BY_ENTITY` / `_VALUE_TARGET_ATTR_BY_ENTITY`). Value storage for `lead` and `opportunity` explicitly fails with `ValidationError` until `leads` (Slice 2) and `opportunities` (Slice 3) database tables and target foreign keys are added.
   - Supports all 12 typed field formats: `text`, `long_text`, `integer`, `decimal`, `boolean`, `date`, `single_select`, `multi_select`, `url`, `email`, `phone`, and `currency` (`Numeric(18, 4)` + 3-letter ISO-4217 `currency_code`, no floating-point monetary arithmetic).
   - Typed storage in `custom_field_values` uses explicit foreign keys (`account_id`, `contact_id`) plus `ck_cfv_exactly_one_target` and composite foreign key `fk_cfv_org_entity_def (organization_id, entity_type, field_definition_id)` instead of an unchecked polymorphic `record_id`.
   - Archiving a field definition sets `status = 'archived'`, blocks new assignments/edits to that key, and preserves historical `custom_field_values` rows for reads.

## 2. Database Migration

- Authoritative Alembic revisions:
  - `backend/migrations/versions/20261209_0003_crm_foundation_slice1.py` (`down_revision = "20261209_0002"`) — creates `teams`, `team_memberships`, `accounts`, `contacts`, `account_contacts`, `custom_field_definitions`, and `custom_field_values`.
  - `backend/migrations/versions/20261209_0004_slice1a_team_case_insensitive_unique.py` (`down_revision = "20261209_0003"`) — adds `uq_teams_org_lower_name` (`organization_id`, `lower(name)`) for database-level case-insensitive team name uniqueness.
- All tenant-owned child tables enforce composite foreign keys including `organization_id`.

## 3. RBAC Permissions Added

Defined in `backend/platform/authorization/permissions.py`:

| Permission | Owner | Admin | Manager | Employee |
|---|---:|---:|---:|---:|
| `org.teams.read` | Yes | Yes | Yes | Yes |
| `org.teams.manage` | Yes | Yes | No | No |
| `crm.records.read` | Yes | Yes | Yes | Yes |
| `crm.records.write` | Yes | Yes | Yes | Yes |
| `crm.records.archive` | Yes | Yes | Yes | No |
| `crm.fields.read` | Yes | Yes | Yes | Yes |
| `crm.fields.manage` | Yes | Yes | No | No |

## 4. API Endpoints (`/api/v1`)

All endpoints require authentication and active tenant context (`require_permission` + `get_active_tenant_context` + `X-Organization-ID` or active org claim) and cookie CSRF checks where applicable.

- **Teams (`/api/v1/teams`)**
  - `POST /api/v1/teams` (`org.teams.manage`)
  - `GET /api/v1/teams?include_inactive=false` (`org.teams.read`)
  - `GET /api/v1/teams/{team_id}` (`org.teams.read`)
  - `PATCH /api/v1/teams/{team_id}` (`org.teams.manage`)
  - `GET /api/v1/teams/{team_id}/members?include_removed=false` (`org.teams.read`)
  - `POST /api/v1/teams/{team_id}/members` (`org.teams.manage`)
  - `DELETE /api/v1/teams/{team_id}/members/{membership_id}` (`org.teams.manage`)

- **Custom Fields (`/api/v1/custom-fields`)**
  - `POST /api/v1/custom-fields` (`crm.fields.manage`)
  - `GET /api/v1/custom-fields?entity_type=&include_archived=false` (`crm.fields.read`)
  - `GET /api/v1/custom-fields/{definition_id}` (`crm.fields.read`)
  - `PATCH /api/v1/custom-fields/{definition_id}` (`crm.fields.manage`)
  - `POST /api/v1/custom-fields/{definition_id}/archive` (`crm.fields.manage`)

- **Accounts (`/api/v1/accounts`)**
  - `POST /api/v1/accounts` (`crm.records.write`)
  - `GET /api/v1/accounts?status=active&search=&limit=50&offset=0` (`crm.records.read`)
  - `GET /api/v1/accounts/{account_id}` (`crm.records.read`)
  - `PATCH /api/v1/accounts/{account_id}` (`crm.records.write`)
  - `POST /api/v1/accounts/{account_id}/archive` (`crm.records.archive`)
  - `POST /api/v1/accounts/{account_id}/contacts` (`crm.records.write`)
  - `GET /api/v1/accounts/{account_id}/contacts?include_ended=false` (`crm.records.read`)
  - `PATCH /api/v1/accounts/{account_id}/contacts/{relationship_id}` (`crm.records.write`)
  - `POST /api/v1/accounts/{account_id}/contacts/{relationship_id}/end` (`crm.records.write`)

- **Contacts (`/api/v1/contacts`)**
  - `POST /api/v1/contacts` (`crm.records.write`)
  - `GET /api/v1/contacts?status=active&search=&limit=50&offset=0` (`crm.records.read`)
  - `GET /api/v1/contacts/{contact_id}` (`crm.records.read`)
  - `PATCH /api/v1/contacts/{contact_id}` (`crm.records.write`)
  - `POST /api/v1/contacts/{contact_id}/archive` (`crm.records.archive`)
  - `GET /api/v1/contacts/{contact_id}/accounts?include_ended=false` (`crm.records.read`)

## 5. Frontend Integration Contract

`apps/web` currently provides the single-page P0/P1 foundation shell (`apps/web/src/app/page.tsx`) without CRM route navigation. Because this slice targets backend CRM foundation without altering the existing frontend structure, UI screens will consume these contracts in the next UI/CRM slice via `MatrixApiClient` (`credentials: "include"`, `X-CSRF-Token`, optional `X-Organization-ID`):

- **`currency` custom fields:** Submit `{ "amount": "125000.75", "currency": "USD" }` (send decimal amounts as strings to avoid JS float precision loss). Responses return `{ "amount": "125000.7500", "currency": "USD" }`.
- **`decimal` custom fields:** Submit numeric strings or finite numbers (`<= 4` decimal places); responses return normalized decimal strings.
- **`date` custom fields:** Use `YYYY-MM-DD` strings.
- **PATCH semantics:** Omit unchanged keys; include explicit `null` only when clearing optional fields or optional custom-field values.
- **Archived records/fields:** Read responses for existing records continue to include historical `custom_fields` from archived definitions and `ended` entries from `account_contacts` when `include_ended=true`.
