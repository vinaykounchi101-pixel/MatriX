# MatriX — CRM Slice 3: Configurable Pipelines & Opportunities

This document records the backend schema, RBAC permissions, Opportunity CRUD & stage-transition validation, custom-field `opportunity_id` integration, and Next.js web screens implemented in **CRM Slice 3**.

## 1. Scope & Product Boundaries Preserved

- Implements configurable tenant-scoped Pipelines (`pipelines`) and ordered Stages (`pipeline_stages`), plus tenant-scoped Opportunities (`opportunities`), atomic stage transitions, and Opportunity custom-field value storage (`custom_field_values.opportunity_id`).
- Preserves separation between Leads, Contacts, Accounts, and Opportunities: an Opportunity may optionally reference a `lead_id` in the same tenant without triggering Lead conversion or altering the Lead record.
- **Explicitly deferred (out of scope):** Activities, Tasks, customer timeline aggregation, Lead conversion, AI call analysis, Call recording/Android ingestion, workflow automation builder, forecasting, and bulk import/export.

## 2. Database Schema & Migration (`20261210_0008`)

- Revision [20261210_0008_slice3_pipelines_and_opportunities.py](file:///e:/Projects/MatriX/backend/migrations/versions/20261210_0008_slice3_pipelines_and_opportunities.py) (`down_revision = "20261209_0007"`):
  - **`pipelines`:** Tenant-scoped configurable pipelines (`name`, `description`, `is_default`, `status`, `archived_at`, `created_by_user_id`), partial unique active name index (`ix_pipelines_org_active_name_lower`), and single active default index (`ix_pipelines_org_active_default`).
  - **`pipeline_stages`:** Ordered stages (`pipeline_id`, `name`, `stage_category` `open|won|lost`, `display_order`, `required_fields_json`, `requires_lost_reason`, `is_active`, `deactivated_at`), composite FK to `pipelines(organization_id, id) (CASCADE)`, unique `(organization_id, pipeline_id, id)`, and active case-insensitive stage name uniqueness per pipeline.
  - **`opportunities`:** Tenant-scoped Deals/Opportunities (`title`, `description`, `pipeline_id`, `stage_id`, `amount` `Numeric(18,4)`, `currency_code`, `expected_close_date`, `lost_reason`, `closed_at`, `owner_membership_id`, `assigned_team_id`, `account_id`, `contact_id`, `lead_id`, `status`, `archived_at`, `created_by_user_id`), composite FKs:
    - `(organization_id, pipeline_id)` → `pipelines(organization_id, id) (RESTRICT)`
    - `(organization_id, pipeline_id, stage_id)` → `pipeline_stages(organization_id, pipeline_id, id) (RESTRICT)` (guarantees stage-belongs-to-pipeline at DB level)
    - Nullable same-tenant composite FKs (`owner_membership_id`, `assigned_team_id`, `account_id`, `contact_id`, `lead_id`) with `ON DELETE NO ACTION` so deleting a referenced record never attempts to null non-null `organization_id`.
  - **`custom_field_values` extension:** Adds nullable `opportunity_id`, composite FK `fk_cfv_org_opportunity (CASCADE)`, partial unique index `ix_cfv_unique_opportunity`, and updated `ck_cfv_exactly_one_target` covering `account`, `contact`, `lead`, and `opportunity`.

## 3. Default Pipeline Choice

Because the approved PRD (`Open owner decision #5`) and SRS leave exact initial pipeline names/stages unspecified, Slice 3 idempotently seeds one industry-neutral default pipeline (**`Standard Pipeline`**, `is_default=true`) on first access via `PipelineService.ensure_default_pipeline_in_transaction` with four stages:

1. `Qualification` (`open`, order `1`)
2. `Proposal / Evaluation` (`open`, order `2`)
3. `Won / Completed` (`won`, order `3`)
4. `Lost / Closed` (`lost`, order `4`, `requires_lost_reason=true`)

Organizations can rename, reorder, extend, replace default, or deactivate unused stages safely without breaking historical records.

## 4. Permissions & Record Visibility

- Added `Permission.CRM_PIPELINES_READ` (granted to all 6 canonical roles) and `Permission.CRM_PIPELINES_MANAGE` (granted to `owner` and `admin`, matching `crm.fields.manage` and `crm.duplicate_rules.manage`).
- Opportunity record scope (`OpportunityService`):
  - `owner`, `admin`, `auditor`: organization-wide read (`auditor` denied on create/update/transition/archive).
  - `manager`: active team scope (`crm.scope.team` + `crm.records.write` + `crm.records.assign` + `crm.records.archive`); restricted to active teams and their members.
  - `supervisor`: team-scoped read-only across Opportunities in active assigned teams (and unrouted Opportunities owned by active team members), failing closed on zero active teams, inactive teams, removed memberships, global unassigned records, or cross-team Opportunities.
  - `employee`: own Opportunities + unassigned team-queue Opportunities within active assigned teams (`crm.records.assign` / `crm.records.archive` denied).

## 5. API Endpoints & Frontend Screens

- **Pipelines API (`/api/v1/pipelines`):** `GET ""`, `POST ""`, `GET /{pipeline_id}`, `PATCH /{pipeline_id}`, `POST /{pipeline_id}/archive`, `POST /{pipeline_id}/stages`, `PATCH /{pipeline_id}/stages/{stage_id}`, `POST /{pipeline_id}/stages/reorder`, `POST /{pipeline_id}/stages/{stage_id}/deactivate`, `POST /{pipeline_id}/stages/{stage_id}/reactivate`.
- **Opportunities API (`/api/v1/opportunities`):** `POST ""`, `GET ""` (search, `status`, `pipeline_id`, `stage_id`, relationship/owner/team filters, pagination), `GET /{opportunity_id}`, `PATCH /{opportunity_id}`, `POST /{opportunity_id}/transition`, `POST /{opportunity_id}/archive`, `GET /{opportunity_id}/history`.
- **Web Frontend (`apps/web`):**
  - `/pipelines` ([page.tsx](file:///e:/Projects/MatriX/apps/web/src/app/pipelines/page.tsx), [pipeline-workspace.tsx](file:///e:/Projects/MatriX/apps/web/src/features/pipelines/pipeline-workspace.tsx)) — pipeline CRUD, archive confirmation, ordered stage creation/editing (`name`, `stage_category`, core & active `opportunity` `custom_fields.<key>` required fields, `requires_lost_reason`), active-stage reordering, and deactivate/reactivate toggles.
  - `/opportunities` ([page.tsx](file:///e:/Projects/MatriX/apps/web/src/app/opportunities/page.tsx), [opportunity-workspace.tsx](file:///e:/Projects/MatriX/apps/web/src/features/opportunities/opportunity-workspace.tsx)) — search/filter/paginated list, create/edit/archive confirmation, owner & team assignment (`crm.records.assign`), optional Account/Contact/Lead association (without Lead conversion), dynamic custom fields (`entity_type="opportunity"`), stage transition form, and chronological stage/lifecycle history.
  - Navigation links updated in [app-shell.tsx](file:///e:/Projects/MatriX/apps/web/src/components/layout/app-shell.tsx).
