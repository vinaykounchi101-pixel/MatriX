# MatriX — Recommended Repository Folder Structure

**Document ID:** MAT-ARCH-001  
**Version:** 0.1  
**Date:** 9 December 2026  
**Aligned documents:** MatriX SRS v1.1 and MatriX TDD v0.1  
**Status:** Proposed repository blueprint; technology-specific backend and Android folders remain adaptable.

---

## 1. Repository strategy

### Recommendation: one monorepo for the initial product

Use one repository to coordinate the web app, Android app, backend, workers, shared API contracts, documentation, and deployment configuration. This is a repository organization recommendation, not a requirement that every component use the same language or release cadence.

Benefits:
- One source of truth for API contracts and architecture decisions.
- Easier coordinated changes across web, Android, and backend.
- Shared CI checks and documentation.
- Clear ownership boundaries without premature repository fragmentation.

Split repositories later only if independent team ownership, access control, release cadence, or tooling constraints justify it.

### Proposed top-level structure

```text
matrix/
├── apps/
│   ├── web/                    # Next.js + TypeScript management application
│   ├── android/                # Employee Android app; framework/language OPEN
│   ├── api/                    # Backend API entry point; framework/runtime OPEN
│   └── worker/                 # Background worker entry point; runtime OPEN
│
├── packages/
│   ├── api-contracts/          # OpenAPI/schema/contracts shared by clients and API
│   ├── domain-kernel/          # Stable shared primitives only
│   ├── typescript-config/      # Shared TS compiler configuration
│   ├── lint-config/            # Shared lint rules where applicable
│   └── ui/                     # Shared web UI primitives, if justified
│
├── backend/
│   ├── modules/                # Backend domain modules (see detailed tree)
│   ├── platform/               # Cross-cutting backend infrastructure
│   └── migrations/             # Database migrations, if centralized
│
├── contracts/
│   ├── api/                    # Versioned API contract sources
│   ├── events/                 # Background event/job payload schemas
│   └── ai/                     # AI input/output schemas and prompt versions
│
├── infrastructure/
│   ├── environments/           # Environment definitions; no secrets
│   ├── containers/             # Container build definitions, if used
│   ├── deployment/             # Deployment manifests and release configuration
│   ├── observability/          # Dashboards/alerts/configuration
│   └── scripts/                # Safe operational scripts
│
├── docs/
│   ├── product/
│   ├── architecture/
│   ├── adr/
│   ├── api/
│   ├── data/
│   ├── security/
│   ├── ai/
│   ├── operations/
│   ├── testing/
│   └── release/
│
├── tests/
│   ├── contract/
│   ├── integration/
│   ├── e2e/
│   ├── tenant-isolation/
│   ├── performance/
│   ├── security/
│   └── fixtures/
│
├── tools/
│   ├── codegen/
│   ├── local-dev/
│   └── quality/
│
├── .github/
│   └── workflows/
│
├── .editorconfig
├── .gitignore
├── .gitattributes
├── README.md
├── CONTRIBUTING.md
├── SECURITY.md
├── CODEOWNERS
└── [root build/workspace files selected after tooling decisions]
```

The bracketed root build/workspace files are intentionally not prescribed. Select package/workspace tooling after confirming the backend and Android stacks.

---

## 2. Detailed application structure

### 2.1 Web app — `apps/web/`

Confirmed framework: Next.js + TypeScript. Exact routing/rendering strategy and UI libraries remain implementation decisions.

```text
apps/web/
├── public/
│   ├── icons/
│   ├── images/
│   └── fonts/
│
├── src/
│   ├── app/                         # Route definitions and route layouts
│   │   ├── (auth)/
│   │   │   ├── sign-in/
│   │   │   ├── forgot-password/
│   │   │   └── invitation/
│   │   ├── (workspace)/
│   │   │   ├── layout.tsx
│   │   │   ├── dashboard/
│   │   │   ├── crm/
│   │   │   │   ├── leads/
│   │   │   │   ├── contacts/
│   │   │   │   ├── accounts/
│   │   │   │   ├── opportunities/
│   │   │   │   └── activities/
│   │   │   ├── tasks/
│   │   │   ├── calls/
│   │   │   │   ├── recordings/
│   │   │   │   └── review/
│   │   │   ├── reports/
│   │   │   └── settings/
│   │   │       ├── organization/
│   │   │       ├── members/
│   │   │       ├── roles/
│   │   │       ├── teams/
│   │   │       ├── pipelines/
│   │   │       └── industry/
│   │   └── (platform)/              # Restricted platform operations routes
│   │
│   ├── features/                    # Domain-oriented UI and client behavior
│   │   ├── auth/
│   │   ├── organizations/
│   │   ├── members/
│   │   ├── roles-permissions/
│   │   ├── teams/
│   │   ├── crm/
│   │   │   ├── leads/
│   │   │   ├── contacts/
│   │   │   ├── accounts/
│   │   │   ├── opportunities/
│   │   │   ├── pipelines/
│   │   │   ├── activities/
│   │   │   └── tasks/
│   │   ├── recordings/
│   │   ├── call-intelligence/
│   │   ├── review-corrections/
│   │   ├── analytics/
│   │   ├── audit/
│   │   └── platform-operations/
│   │
│   ├── components/
│   │   ├── layout/
│   │   ├── navigation/
│   │   ├── forms/
│   │   ├── data-display/
│   │   ├── feedback/
│   │   └── primitives/
│   │
│   ├── lib/
│   │   ├── api/                     # Typed API client; no direct DB access
│   │   ├── auth/
│   │   ├── organization-context/
│   │   ├── permissions/
│   │   ├── validation/
│   │   ├── formatting/
│   │   └── telemetry/
│   │
│   ├── hooks/
│   ├── styles/
│   ├── types/
│   └── middleware.ts                # Only where appropriate; server is authoritative
│
├── tests/
│   ├── unit/
│   ├── component/
│   └── e2e/
│
├── .env.example                     # Names/placeholders only; no real secrets
├── next.config.* 
├── tsconfig.json
└── package.json
```

**Web rules**
- Route files compose features; they should not contain all domain logic.
- `features/` owns UI workflows for each domain.
- `lib/api/` is the only normal path to backend APIs.
- UI permission checks improve UX only; backend authorization remains authoritative.
- Clear organization-scoped caches on organization switch/logout/revocation.
- Do not store provider secrets in browser-visible environment variables.

### 2.2 Android app — `apps/android/`

Framework/language is OPEN. This is a logical feature layout; adapt package/module naming to the chosen Android technology.

```text
apps/android/
├── app/                             # Application entry point and navigation
├── core/
│   ├── authentication/
│   ├── organization-context/
│   ├── networking/
│   ├── secure-storage/
│   ├── permissions/
│   ├── database-or-cache/
│   ├── file-access/
│   ├── upload/
│   ├── sync/
│   ├── notifications/
│   └── telemetry/
│
├── features/
│   ├── sign-in/
│   ├── home/
│   ├── assigned-work/
│   ├── leads/
│   ├── customers/
│   ├── opportunities/
│   ├── tasks/
│   ├── activities/
│   ├── recording-import/
│   ├── recording-upload/
│   ├── processing-status/
│   └── profile/
│
├── domain/
│   ├── models/
│   ├── repositories/
│   └── use-cases/
│
├── data/
│   ├── remote/
│   ├── local/
│   ├── mappers/
│   └── repositories/
│
├── platform/
│   ├── audio-file-picker/
│   ├── background-upload/
│   └── device-compatibility/
│
├── resources/
└── tests/
    ├── unit/
    ├── integration/
    └── device/
```

**Android rules**
- Manual audio import is the P0 baseline.
- Device-specific automatic call recording must not be assumed.
- Use platform-approved secure storage for authentication material.
- Upload retries must be idempotent and visible.
- Local caching/offline writes must be explicitly scoped and designed; do not add broad offline sync without conflict rules.
- Test on the actual pilot device/OS matrix.

### 2.3 Backend API — `apps/api/`

The backend framework is OPEN. The tree below describes responsibilities independent of framework conventions.

```text
apps/api/
├── src/
│   ├── entrypoint/                  # Application bootstrap and HTTP adapter
│   ├── config/                      # Validated runtime configuration
│   ├── middleware/
│   │   ├── authentication/
│   │   ├── organization-context/
│   │   ├── authorization/
│   │   ├── correlation/
│   │   ├── rate-limiting/
│   │   └── error-handling/
│   ├── routes-or-controllers/       # Transport layer only
│   ├── request-validation/
│   ├── response-mapping/
│   └── main.*
│
├── tests/
└── README.md
```

Keep HTTP concerns in this app. Domain behavior belongs in backend modules, not controllers.

### 2.4 Background worker — `apps/worker/`

```text
apps/worker/
├── src/
│   ├── entrypoint/
│   ├── consumers/
│   │   ├── recording-validation/
│   │   ├── transcription/
│   │   ├── ai-analysis/
│   │   ├── notification-delivery/
│   │   ├── import-export/
│   │   └── retention-deletion/
│   ├── scheduling/
│   ├── retry-policy/
│   ├── dead-letter-or-failure-review/
│   ├── health/
│   └── main.*
├── tests/
└── README.md
```

The exact worker/queue technology is OPEN. Consumers must be idempotent, tenant-aware, observable, and safe after restart.

---

## 3. Backend domain module structure

### 3.1 Recommended module layout

```text
backend/modules/
├── identity-access/
│   ├── domain/
│   ├── application/
│   ├── ports/
│   ├── adapters/
│   └── tests/
│
├── organization/
│   ├── domain/
│   ├── application/
│   ├── ports/
│   ├── adapters/
│   └── tests/
│
├── crm/
│   ├── domain/
│   ├── application/
│   ├── ports/
│   ├── adapters/
│   └── tests/
│
├── industry-configuration/
│   ├── domain/
│   ├── application/
│   ├── ports/
│   ├── adapters/
│   └── tests/
│
├── recording/
│   ├── domain/
│   ├── application/
│   ├── ports/
│   ├── adapters/
│   └── tests/
│
├── ai-orchestration/
│   ├── domain/
│   ├── application/
│   ├── ports/
│   ├── adapters/
│   └── tests/
│
├── review/
│   ├── domain/
│   ├── application/
│   ├── ports/
│   ├── adapters/
│   └── tests/
│
├── analytics/
│   ├── domain/
│   ├── application/
│   ├── ports/
│   ├── adapters/
│   └── tests/
│
├── workflow-jobs/
│   ├── domain/
│   ├── application/
│   ├── ports/
│   ├── adapters/
│   └── tests/
│
├── notifications/
│   ├── domain/
│   ├── application/
│   ├── ports/
│   ├── adapters/
│   └── tests/
│
├── audit/
│   ├── domain/
│   ├── application/
│   ├── ports/
│   ├── adapters/
│   └── tests/
│
└── platform-operations/
    ├── domain/
    ├── application/
    ├── ports/
    ├── adapters/
    └── tests/
```

### 3.2 What belongs in each layer

| Layer | Responsibility | Example contents |
|---|---|---|
| `domain/` | Business concepts and invariants | Entities, value objects, state transitions, domain policies |
| `application/` | Use cases and orchestration | Create lead, invite member, complete upload, review AI result |
| `ports/` | Interfaces required from outside | Repository, storage, AI, clock, queue, notification interfaces |
| `adapters/` | Concrete infrastructure implementations | Database repositories, provider clients, queue publisher, object storage |
| `tests/` | Module-level verification | Unit and module integration tests |

If the selected language/framework uses different naming conventions, preserve the separation of responsibilities rather than forcing these exact folder names.

### 3.3 Cross-cutting backend platform

```text
backend/platform/
├── context/
│   ├── request-context/
│   ├── tenant-context/
│   └── actor-context/
├── authorization/
│   ├── permission-catalog/
│   ├── policy-engine/
│   └── scope-evaluation/
├── persistence/
│   ├── migration-runner/
│   ├── transaction/
│   └── tenant-query-guard/
├── messaging/
│   ├── outbox/
│   ├── event-envelope/
│   └── idempotency/
├── storage/
├── ai-providers/
├── notification-providers/
├── observability/
├── security/
├── errors/
├── clock/
└── shared-kernel/
```

Keep cross-cutting code small. Business-specific logic belongs in its owning module.

---

## 4. Contracts and schemas

```text
contracts/
├── api/
│   ├── v1/
│   │   ├── identity/
│   │   ├── organizations/
│   │   ├── members/
│   │   ├── crm/
│   │   ├── activities-tasks/
│   │   ├── recordings/
│   │   ├── ai-results/
│   │   ├── analytics/
│   │   └── audit/
│   └── README.md
│
├── events/
│   ├── recording-uploaded/
│   ├── recording-validated/
│   ├── transcription-requested/
│   ├── transcription-completed/
│   ├── ai-analysis-requested/
│   ├── ai-analysis-completed/
│   ├── ai-analysis-failed/
│   ├── notification-requested/
│   └── retention-deletion-requested/
│
└── ai/
    ├── transcript/
    ├── call-summary/
    ├── extraction/
    ├── evidence/
    ├── review/
    ├── prompt-versions/
    └── evaluation/
```

Rules:
- Version external contracts.
- Validate all inbound event/job payloads.
- Include tenant and correlation context where appropriate.
- Do not include secrets or unnecessary personal data in event payloads.
- Make schema evolution backward-compatible where independently deployed consumers exist.
- AI output schemas must distinguish fact, inference, recommendation, evidence, and uncertainty.

---

## 5. Database and migrations

The database engine and migration tool are OPEN. Choose one migration ownership strategy and document it. Avoid duplicate competing migration directories.

**Preferred logical organization if migrations are centralized:**

```text
backend/migrations/
├── README.md
├── versions/
├── seed/
│   ├── system-permissions/
│   └── development-only/
├── fixtures/
└── verification/
```

If the chosen framework strongly standardizes migrations inside `apps/api`, keep them there instead and remove the centralized folder. Do not maintain both.

Documentation for the data model:

```text
docs/data/
├── conceptual-data-model.md
├── logical-data-model.md
├── data-dictionary.md
├── tenant-ownership-matrix.md
├── data-classification.md
├── retention-deletion-matrix.md
├── migration-policy.md
└── index-and-query-guidelines.md
```

Do not commit real customer data or production database dumps as fixtures.

---

## 6. Documentation structure

```text
docs/
├── product/
│   ├── MatriX_SRS_v1.1_Consolidated_Final.md
│   ├── scope-and-release-priorities.md
│   └── pilot-industry-workflows.md
│
├── architecture/
│   ├── MatriX_TDD_v0.1.md
│   ├── system-context.md
│   ├── logical-architecture.md
│   ├── module-boundaries.md
│   ├── deployment-view.md
│   └── architecture-review-checklist.md
│
├── adr/
│   ├── README.md
│   ├── ADR-001-android-technology.md
│   ├── ADR-002-backend-framework.md
│   ├── ADR-003-database-and-tenancy.md
│   ├── ADR-004-authentication-and-sessions.md
│   ├── ADR-005-object-storage.md
│   ├── ADR-006-ai-provider-and-models.md
│   ├── ADR-007-jobs-and-queue.md
│   ├── ADR-008-hosting-and-deployment.md
│   ├── ADR-009-notifications.md
│   ├── ADR-010-realtime-updates.md
│   ├── ADR-011-search.md
│   ├── ADR-012-observability.md
│   ├── ADR-013-retention-policy.md
│   ├── ADR-014-recording-consent-policy.md
│   ├── ADR-015-pilot-industries.md
│   ├── ADR-016-ai-quality-thresholds.md
│   ├── ADR-017-nfr-targets.md
│   ├── ADR-018-billing-and-metering.md
│   ├── ADR-019-industry-configuration.md
│   └── ADR-020-data-import-and-migration.md
│
├── api/
│   ├── api-guidelines.md
│   ├── authentication.md
│   ├── authorization.md
│   ├── error-contract.md
│   ├── pagination-filtering.md
│   └── idempotency.md
│
├── security/
│   ├── threat-model.md
│   ├── tenant-isolation.md
│   ├── secure-file-upload.md
│   ├── secrets-management.md
│   ├── privacy-and-recording.md
│   ├── incident-response.md
│   └── security-review-checklist.md
│
├── ai/
│   ├── ai-output-contract.md
│   ├── evidence-and-provenance.md
│   ├── human-review-policy.md
│   ├── evaluation-plan.md
│   ├── provider-comparison.md
│   └── cost-controls.md
│
├── operations/
│   ├── environments.md
│   ├── deployment.md
│   ├── rollback.md
│   ├── backup-restore.md
│   ├── job-recovery.md
│   ├── provider-outages.md
│   └── runbooks/
│
├── testing/
│   ├── test-strategy.md
│   ├── requirements-traceability-matrix.md
│   ├── tenant-isolation-test-plan.md
│   ├── ai-evaluation-test-plan.md
│   └── device-compatibility-matrix.md
│
└── release/
    ├── pilot-readiness-checklist.md
    ├── release-checklist.md
    └── known-limitations.md
```

---

## 7. Testing structure

```text
tests/
├── contract/
│   ├── api/
│   ├── events/
│   └── ai-schemas/
│
├── integration/
│   ├── identity/
│   ├── organization/
│   ├── crm/
│   ├── recording/
│   ├── ai/
│   ├── jobs/
│   └── notifications/
│
├── e2e/
│   ├── owner-admin/
│   ├── manager-supervisor/
│   ├── employee/
│   └── recording-to-ai/
│
├── tenant-isolation/
│   ├── api/
│   ├── database/
│   ├── storage/
│   ├── jobs/
│   ├── search-analytics/
│   ├── cache/
│   └── notifications/
│
├── security/
├── performance/
├── recovery/
└── fixtures/
    ├── synthetic-crm/
    ├── synthetic-audio-metadata/
    └── ai-evaluation/
```

Use synthetic or explicitly approved anonymized fixtures. Never commit real customer recordings, transcripts, credentials, or production exports.

---

## 8. Infrastructure and environment structure

```text
infrastructure/
├── environments/
│   ├── development/
│   ├── staging/
│   └── production/
│
├── containers/
│   ├── web/
│   ├── api/
│   └── worker/
│
├── deployment/
│   ├── web/
│   ├── api/
│   ├── worker/
│   ├── database/
│   ├── storage/
│   └── networking/
│
├── observability/
│   ├── dashboards/
│   ├── alerts/
│   ├── log-policies/
│   └── service-instrumentation/
│
└── scripts/
    ├── health-checks/
    ├── backup-restore/
    ├── migration/
    └── tenant-operations/
```

These folders describe logical ownership only. The actual IaC/deployment format and cloud vendor are OPEN. Never commit real secrets, service-account keys, private certificates, or production environment files.

---

## 9. CI/CD and repository governance

### 9.1 CI checks

The exact workflow depends on the selected toolchain, but the pipeline should cover:
1. Formatting and linting.
2. Static type checks.
3. Unit tests.
4. Module/integration tests.
5. API/event schema validation.
6. Tenant-isolation test suite.
7. Dependency and secret scanning.
8. Build web/API/worker/Android artifacts as applicable.
9. Migration validation.
10. Staging smoke tests before production promotion.

### 9.2 Branch and review conventions

Suggested:
- `main`: protected, releasable branch.
- Short-lived feature branches.
- Pull requests required for merge.
- CI must pass before merge.
- Security-sensitive, tenant-isolation, auth, and data-migration changes require designated reviewer approval.
- Use CODEOWNERS to assign module owners when team structure is known.
- No direct production hotfix without a recorded review and follow-up PR.

### 9.3 Root governance files

| File | Purpose |
|---|---|
| `README.md` | Product overview, architecture links, local setup entry point |
| `CONTRIBUTING.md` | Branching, coding, testing, PR expectations |
| `SECURITY.md` | Vulnerability reporting and security policy |
| `CODEOWNERS` | Review ownership |
| `.editorconfig` | Consistent editor behavior |
| `.gitignore` | Exclude generated files, secrets, local artifacts |
| `.env.example` | Variable names and safe placeholders only |

---

## 10. Naming and code organization rules

1. Organize by business capability/feature, not only by technical file type.
2. Keep transport controllers thin; use application use cases.
3. Keep business rules in domain/application modules, not UI components.
4. Each module owns its persistence interface and invariants.
5. Avoid direct cross-module table access.
6. Keep shared kernel minimal and stable.
7. Use explicit names: `recording-processing-run`, `tenant-context`, `ai-output-review`.
8. Avoid generic dumping folders such as `misc`, `common2`, `helpers-all`, or giant `utils`.
9. Separate original AI output from human corrections.
10. Separate media objects from recording metadata.
11. Keep environment configuration outside source code and validate it at startup.
12. Use migration files for schema changes; never rely on manual production schema edits.
13. Add tests next to modules or in the central test tree according to one consistent convention.
14. Do not add microservice folders or deployment units until an ADR justifies them.
15. Do not introduce a separate shared frontend/backend model package if it creates unsafe coupling; API contracts are the boundary.

---

## 11. P0 implementation subset

Do not create every future folder as an empty placeholder on day one. Start with the following active modules:

- Identity & Access
- Organization
- CRM
- Recording
- AI Orchestration
- Review
- Workflow & Jobs
- Audit
- Notifications (only essential channels)
- Analytics (basic tenant-scoped reports)
- Platform Operations (minimum restricted support controls)

P1/P2 capabilities can be added when approved requirements and use cases exist.

---

## 12. Folder structure decision checklist

- [ ] Confirm monorepo approach.
- [ ] Select backend language/framework and adapt `apps/api` and `backend/modules`.
- [ ] Select Android technology and adapt `apps/android`.
- [ ] Select database and choose one migration ownership location.
- [ ] Select API contract format and generation strategy.
- [ ] Select queue/job mechanism.
- [ ] Select object storage and upload approach.
- [ ] Select CI/workspace tooling.
- [ ] Define module owners and CODEOWNERS.
- [ ] Create only active P0 folders initially.
- [ ] Add architecture decision records before committing open technology choices.

**End of MatriX Repository Structure v0.1**
