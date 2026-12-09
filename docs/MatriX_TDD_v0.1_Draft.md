# MatriX — Technical Design Document (TDD)

**Document ID:** MAT-TDD-001  
**Version:** 0.1 — Initial Technical Design Baseline  
**Date:** 9 December 2026  
**Status:** Draft for architecture review; not an implementation authorization  
**Product:** MatriX — Universal CRM and AI Call Intelligence Platform  
**Requirements baseline:** `MatriX_SRS_v1.1_Consolidated_Final.md` (MAT-SRS-001)

---

## Document control

| Field | Value |
|---|---|
| Product | MatriX |
| Document | Technical Design Document |
| Version | 0.1 |
| Source baseline | MatriX SRS v1.1 |
| Confirmed application technology | Web: Next.js + TypeScript |
| Other stack choices | Open; must be approved through ADRs |
| Intended readers | Product owner, architects, backend, web, Android, AI, QA, security, DevOps |
| Status | Draft; decisions marked OPEN are not approved |

## 1. Purpose and design rules

This document translates the MatriX SRS into a technical design that can guide architecture, implementation, testing, and operations. It is intentionally explicit about the boundary between confirmed requirements, recommended design direction, and unresolved technology choices.

### 1.1 Normative language

- **MUST**: required by the SRS or necessary to preserve a stated security/reliability property.
- **SHOULD**: recommended design unless an approved ADR records a reason to differ.
- **MAY**: optional.
- **PROPOSED**: a design proposal requiring review.
- **OPEN**: unresolved; do not implement as a settled decision.

### 1.2 Source-of-truth hierarchy

1. Approved MatriX product decisions and change-controlled SRS requirements.
2. This TDD after architecture review and approval.
3. Approved Architecture Decision Records (ADRs).
4. API contracts, schema definitions, and module specifications.
5. Implementation details.

If this TDD conflicts with the SRS, the SRS remains authoritative until the product owner approves a change. No technology choice from another product or prior project is implicitly inherited.

### 1.3 Core design principles

1. Universal CRM foundation with configurable industry-specific behavior.
2. Tenant isolation enforced at every trusted boundary, not by UI filtering.
3. Server-side authorization; clients are never trusted to establish permissions.
4. Recording and AI work is asynchronous, observable, retryable, and idempotent.
5. Original evidence and original model output are preserved; human corrections are separate.
6. AI output is assistive, evidence-linked, uncertainty-aware, and never an autonomous authority for consequential decisions.
7. External providers are replaceable behind adapters and contracts.
8. Prefer clear module boundaries and a deployable, operationally simple P0 architecture.
9. Build only the complexity justified by validated pilot requirements.
10. All important requirements must map to design, implementation, and verification evidence.

---

## 2. Scope and system context

### 2.1 Product surfaces

| Surface | Primary users | Responsibility |
|---|---|---|
| Web application | Owner, admin, manager, supervisor, auditor | Organization setup, user administration, CRM management, review, reporting |
| Android application | Employee / field staff | Assigned CRM work, customer context, activities, authorized recording import/upload |
| Restricted platform operations surface | MatriX Super Admin | Tenant/platform support under separate privileged controls |
| Backend application | All clients and integrations | Authentication, authorization, domain rules, APIs, orchestration |
| Background workers | Internal | Upload follow-up, media validation, AI processing, imports, notifications, retries |
| External services | Providers | Storage, AI inference, identity, notifications, hosting, monitoring, as selected |

The web and Android clients are separate applications. They MUST use the same authoritative backend and shared business data model. They MUST NOT independently implement authoritative CRM or permission rules.

### 2.2 System context

```mermaid
flowchart LR
    Owner[Owner / Admin / Manager] --> Web[Web App\nNext.js + TypeScript]
    Employee[Employee] --> Android[Android App\nTechnology OPEN]
    Operator[MatriX Super Admin] --> Ops[Restricted Operations UI\nSurface decision OPEN]
    Web --> API[MatriX Backend API\nFramework OPEN]
    Android --> API
    Ops --> API
    API --> Data[(Authoritative Data Store\nTechnology OPEN)]
    API --> Files[(Object / Media Storage\nProvider OPEN)]
    API --> Jobs[Durable Job / Event Mechanism\nTechnology OPEN]
    Jobs --> Workers[Background Workers]
    Workers --> AI[AI / Speech Provider\nOPEN]
    Workers --> Files
    Workers --> Data
    API --> Notify[Notification Provider\nOPEN]
    API --> Telemetry[Logs / Metrics / Traces\nStack OPEN]
    Workers --> Telemetry
```

This is a logical context diagram, not a vendor or deployment commitment.

### 2.3 In-scope P0 capabilities

- Authentication and organization membership.
- Organization, team/hierarchy, role, and permission management.
- Tenant-scoped universal CRM: leads, contacts, accounts/customers, opportunities/deals, activities, tasks, pipelines and stages.
- Web management workflows.
- Android employee workflows.
- Authorized manual audio import/upload.
- Recording validation, lifecycle, processing status, and safe retry.
- AI transcription and core call intelligence for validated pilot use cases.
- Human review and correction.
- Basic reporting and dashboards.
- Audit, operational visibility, retention/deletion controls, backup/recovery, and tenant isolation tests.

### 2.4 Explicit non-goals for P0

- Guaranteed automatic SIM call recording on all Android devices.
- An iOS employee app.
- Microservices as a mandatory architecture.
- Autonomous consequential AI actions.
- AI-only employment decisions.
- A fully bespoke product implementation for every industry.
- Unapproved vendor, database, backend, Android, hosting, queue, or AI selections.

---

## 3. Architecture decisions and status

### 3.1 Confirmed decisions

| Area | Decision | Status |
|---|---|---|
| Web frontend | Next.js + TypeScript | CONFIRMED |
| Product surfaces | Separate web management app and Android employee app sharing backend/data | REQUIREMENT |
| CRM direction | Shared universal CRM foundation plus configurable industry layer | REQUIREMENT |
| Tenant isolation | End-to-end mandatory security property | REQUIREMENT |
| Recording intake | Authorized manual audio import/upload is P0 baseline | REQUIREMENT |
| AI governance | Evidence-linked, uncertainty-aware, reviewable, correctable | REQUIREMENT |

### 3.2 Architecture recommendations to evaluate

| Proposal | Rationale | Status |
|---|---|---|
| Modular monolith for core backend | Lower P0 operational complexity; explicit domain boundaries | RECOMMENDED, NOT APPROVED |
| Separate asynchronous worker process/deployment | Isolates long-running media/AI work from interactive APIs | RECOMMENDED |
| Relational transactional core | CRM relationships, memberships, constraints, audit and transactions benefit from relational integrity | CANDIDATE; database decision OPEN |
| Transactional outbox or equivalent | Prevents committed state changes from losing required background work | RECOMMENDED |
| Provider adapters | Avoids coupling domain logic to a single AI/storage/notification vendor | RECOMMENDED |
| Contract-first API | Enables web and Android teams to work against stable interfaces | RECOMMENDED |

### 3.3 Open decisions — do not silently finalize

| ADR | Decision | Required investigation / output |
|---|---|---|
| ADR-001 | Android technology | Native/cross-platform comparison; test upload, file access, supported device matrix |
| ADR-002 | Backend framework/runtime | Team capability, security ecosystem, async processing, maintainability, deployment |
| ADR-003 | Database and tenancy strategy | Relational/document options; row-level policy vs centralized repository enforcement; threat analysis |
| ADR-004 | Authentication/session approach | Provider vs self-managed; session/token lifecycle, refresh, revocation, MFA for privileged users |
| ADR-005 | Object storage | Private bucket/container model, signed access, multipart/resumable upload, lifecycle rules |
| ADR-006 | AI and speech providers/models | Language/accent evaluation, quality, cost, privacy, retention, latency, provider portability |
| ADR-007 | Queue/job mechanism | Durability, retries, visibility, dead-letter/recovery, operational burden |
| ADR-008 | Hosting/deployment | Region, data residency, environment separation, availability, backups, cost |
| ADR-009 | Notifications | Push/email/in-app providers, preference and retry behavior |
| ADR-010 | Real-time updates | Polling vs SSE vs WebSocket based on UX and expected concurrency |
| ADR-011 | Search | Database search first vs dedicated index; tenant isolation and index deletion |
| ADR-012 | Observability | Logs, metrics, traces, error reporting, alerting and retention |
| ADR-013 | Retention schedule | Approved retention matrix by data class and legal review |
| ADR-014 | Recording consent/disclosure | Legal/product policy, responsibility split, proof/metadata |
| ADR-015 | Pilot industries/workflows | Representative workflows and configuration validation |
| ADR-016 | AI quality thresholds | Evaluation dataset, acceptance thresholds, release gates |
| ADR-017 | Performance/availability targets | Pilot workload, SLOs, RTO/RPO and measurable budgets |
| ADR-018 | Billing/usage metering | Commercial scope and tenant usage limits |
| ADR-019 | Industry configuration depth | Configurable fields, pipelines, terminology, workflow boundaries |
| ADR-020 | Data migration/import | Initial onboarding sources, mapping, reconciliation and rollback |

Each ADR MUST include context, options, evaluation criteria, decision, consequences, security/privacy implications, and approver/date. Until approved, implementation must keep the relevant choice behind a replaceable boundary.

---

## 4. Logical architecture

### 4.1 Proposed deployment shape

For P0, evaluate a modular monolith with:
- One authoritative backend application/API.
- Independently runnable background worker process(es) using shared domain modules.
- Web client.
- Android client.
- Durable data store.
- Private object/media storage.
- Durable job/event mechanism.
- External provider adapters.
- Centralized operational telemetry.

The API and worker may share code and domain modules but MUST have distinct runtime responsibilities. Do not split into microservices solely to mirror the module list. Extraction should be justified by independent scaling, security isolation, deployment cadence, or team ownership.

### 4.2 Logical modules

| Module | Owns | Must not own |
|---|---|---|
| Identity & Access | Authentication integration, sessions, memberships, roles, permissions | CRM business records |
| Organization | Tenant profile, teams, hierarchy, invitations, membership lifecycle | Platform-wide identity secrets |
| CRM | Leads, contacts, accounts, opportunities, pipelines, stages, activities, tasks | AI inference internals |
| Configuration | Industry profiles, terminology, custom fields, validation and pipeline configuration | Tenant authorization policy |
| Recording | Recording metadata, upload session, validation, lifecycle, retention/deletion coordination | Provider-specific AI prompts |
| AI Orchestration | Processing runs, model/provider adapters, output schema, versioning, usage | Original media bytes as a substitute for object storage |
| Review | Human review, corrections, dispositions, reviewer history | Destructive overwrite of raw model output |
| Analytics | Tenant-scoped read models, aggregates and reports | Cross-tenant customer-level access |
| Workflow & Jobs | Job orchestration, outbox, retries, schedules, idempotency | Unbounded business logic duplication |
| Notifications | Templates, preferences, delivery attempts and status | Authorization decisions |
| Audit | Security and business audit events | Mutable application state |
| Platform Operations | Restricted support workflows, tenant status and operational controls | Implicit unrestricted tenant data access |

### 4.3 Module dependency rules

1. Shared kernel is limited to stable primitives: identifiers, clock abstraction, correlation context, pagination, result/error contracts.
2. Domain modules own their entities, invariants, application services, and persistence interfaces.
3. A module MUST NOT directly modify another module's tables through ad hoc queries.
4. Cross-module changes use application interfaces, domain events, or explicit orchestration.
5. Infrastructure adapters implement module-owned ports.
6. Dependency direction should point toward domain/application rules, not provider SDKs.
7. Avoid circular module dependencies.
8. Shared utilities MUST NOT become a dumping ground for business logic.

### 4.4 Request and job context

A trusted execution context SHOULD carry:
- `request_id` / correlation ID.
- `actor_id` where a human or service actor exists.
- `organization_id` for tenant-scoped work.
- authenticated principal and effective permission context.
- client/application identity and version where useful.
- trace context.
- purpose/support grant metadata for privileged access.

A background job MUST persist the minimum required context and revalidate the actor/service authority and tenant/resource relationship at execution time. Never trust a queue payload alone as proof of authorization.

---

## 5. Tenant isolation and authorization design

### 5.1 Security invariant

Every tenant-owned read, write, search, export, file access, job, event, cache entry, analytics query, and notification MUST be constrained to a validated organization context. Missing or ambiguous context MUST fail closed.

### 5.2 Organization context resolution

1. Authenticate the principal.
2. Resolve the requested active organization from the session or explicit request context.
3. Verify active membership or an approved, scoped platform support grant.
4. Resolve effective roles and permissions for that organization.
5. Apply resource/team/record scope.
6. Pass a typed trusted context into application services and repositories.
7. Record the organization and actor in relevant audit/telemetry events.

The client may indicate the selected organization, but the server MUST validate it. Do not accept an arbitrary `organization_id` as authorization.

### 5.3 Authorization layers

| Layer | Enforcement |
|---|---|
| API boundary | Authentication, organization membership, permission checks, request validation |
| Application service | Use-case authorization and business invariants |
| Data access | Tenant-scoped query methods; no unscoped tenant-owned access path |
| Database | Additional database constraints/policies where selected and supported |
| Object storage | Private objects, scoped keys/metadata, short-lived authorized access |
| Jobs/events | Persisted tenant context and execution-time validation |
| Search/analytics/cache | Tenant partition/filter enforcement and isolation tests |
| Notifications | Validate recipient membership and visibility before delivery |

Database row-level security is a candidate defense-in-depth mechanism, not yet selected. If not used, the chosen repository/data-access strategy must provide equivalent testable enforcement. If used, connection/session context must be set safely and reset between pooled operations.

### 5.4 Data ownership conventions

- Tenant-owned business records include a non-null organization association.
- Foreign-key relationships between tenant-owned records MUST prevent cross-tenant references. A composite key/constraint strategy is a candidate implementation.
- Global reference data must be explicitly classified as global and read-only or governed separately.
- Never infer tenant ownership from a user ID alone.
- Soft deletion, archival, and hard deletion behavior must be specified per entity and data class.

### 5.5 Mandatory tenant isolation test matrix

For each resource family (CRM, tasks, recordings, transcripts, AI outputs, exports, reports, notifications, files):
- Tenant A cannot read Tenant B data.
- Tenant A cannot update/delete Tenant B data by guessing or substituting IDs.
- Cross-tenant relationships are rejected.
- Search/filter/count/aggregate results reveal no Tenant B information.
- Signed file access cannot cross tenant boundaries.
- Background jobs cannot run against another tenant's resource.
- Cache keys cannot collide across tenants.
- Revoked membership loses access according to the approved revocation/session policy.
- Platform support access requires explicit scope and creates audit evidence.

Tests must include negative cases and manipulated identifiers, not only happy-path membership tests.

---

## 6. Identity, organization, roles, and hierarchy

### 6.1 Conceptual entities

| Entity | Purpose |
|---|---|
| User | Global person/account identity |
| Organization | Tenant boundary |
| Membership | User's relationship with an organization and membership state |
| Role | Named permission grouping within a scope |
| Permission | Atomic capability such as `crm.lead.read` |
| MembershipRole | Role assignment to a membership |
| Team / OrgUnit | Configurable hierarchy node |
| TeamMembership | User's relationship to a team or org unit |
| Invitation | Pending/accepted/expired/revoked onboarding invitation |
| SupportGrant | Purpose-limited privileged access to a tenant, if approved |

A user may belong to multiple organizations. The active organization is explicit and validated per request.

### 6.2 Authorization model

Use RBAC as the baseline with explicit scope attributes:
- Organization scope.
- Team scope.
- Assigned-record scope.
- Optional owner/self scope.
- Explicit platform support scope, isolated from tenant roles.

The exact permission catalogue is a product configuration artifact. Roles should map to permissions; code should check permissions, not hard-code role-name strings throughout the application.

### 6.3 Platform Super Admin

- Separate identity/role path from tenant roles.
- Stronger authentication controls are recommended and should be resolved in ADR-004.
- No implicit unrestricted browsing of tenant content.
- Support access must be purpose-bound, least-privilege, time-limited where feasible, and audited.
- Administrative actions require explicit reason/context where appropriate.
- Tenant support should expose operational metadata by default, not customer content unless specifically authorized.

---

## 7. Universal CRM domain design

### 7.1 Canonical P0 concepts

| Entity | Key relationships / notes |
|---|---|
| Lead | Tenant-owned; source, status, owner, qualification data; may convert/link to account/contact |
| Contact | Person; may relate to one or more accounts according to approved relationship model |
| Account/Customer | Person or organization customer representation; terminology may be industry-configured |
| Opportunity/Deal | Tenant-owned; associated account/contact/lead as appropriate; pipeline and stage |
| Pipeline | Configurable sequence for a business process |
| PipelineStage | Ordered stage within a pipeline; stage transition rules may be configured |
| Activity | Interaction/event such as call, meeting, email, note, visit |
| Task | Assigned action with due date, status, owner, and optional related CRM record |
| Note | Human-authored context attached to permitted CRM records |
| CustomFieldDefinition | Tenant/industry configuration describing an extra field |
| CustomFieldValue | Typed value for an entity/record and field definition |
| IndustryProfile | Configuration bundle for terminology, default fields, pipelines, and workflows |

The exact entity attributes, cardinalities, deletion rules, and conversion behavior must be finalized in a separate data dictionary and schema review. This conceptual list does not silently decide unresolved business semantics.

### 7.2 Universal core vs industry configuration

Keep stable cross-industry concepts in the canonical model. Use configuration for:
- Display labels and terminology.
- Optional fields and validation.
- Pipeline names and stage definitions.
- Industry-specific layouts and views.
- Configurable evaluation criteria where supported.
- Workflow triggers/actions within a constrained catalogue.

Do not put every industry-specific concept into one untyped JSON blob. Custom fields require type definitions, validation, indexing/search decisions, permission handling, and migration/version behavior. Industry configuration must be versioned and validated.

### 7.3 CRM invariants

- Every tenant-owned record has an organization.
- Relationships must be tenant-consistent.
- Owner/assignee must be a valid active member where required.
- Pipeline stages must belong to the selected pipeline and tenant/configuration scope.
- Stage changes and ownership changes are auditable where material.
- Deletion must not silently break recording, activity, or audit traceability.
- API-level validation and database constraints must complement one another.

### 7.4 Data model conventions — proposed

- Use stable opaque identifiers; exact identifier type is OPEN.
- Store timestamps in a consistent UTC representation; display in the user's/organization's configured time zone.
- Persist both `created_at` and `updated_at`; preserve actor IDs for material changes.
- Use explicit status fields and lifecycle transition rules.
- Use optimistic concurrency/version fields where concurrent edits can overwrite user work.
- Avoid storing derived AI fields directly on the canonical CRM entity if a separately versioned AI result is more appropriate.
- Define indexes from measured query patterns; all tenant-scoped indexes should consider organization scope.
- Do not finalize database-specific syntax until ADR-003.

---

## 8. Web application design

### 8.1 Confirmed foundation

- Next.js
- TypeScript

No component library, styling framework, client-state library, data-fetching library, rendering mode, or hosting provider is confirmed by the SRS. Select these through implementation-level decisions and document them.

### 8.2 Web application responsibilities

- Authentication and active organization selection.
- Permission-aware navigation and actions.
- Organization, membership, team, role, and configuration workflows.
- CRM list/detail/create/edit workflows.
- Pipeline and task management.
- Recording processing status and permitted media/transcript access.
- AI output review and correction.
- Manager dashboards and scoped reports.
- Audit and operational views according to role.

### 8.3 Suggested feature boundaries

The UI should be organized by product domain, not by a large collection of generic pages. Feature components call typed API client functions; they do not directly access persistence or provider APIs.

### 8.4 Frontend security rules

- Treat every route as potentially directly accessible.
- Server-side authorization remains authoritative; hiding a button is not security.
- Do not put secrets or privileged provider keys in browser bundles.
- Validate authorization on every backend request.
- Avoid persisting sensitive transcript/audio data in browser storage.
- Clear tenant-scoped client caches on logout, membership revocation, and organization switch.
- Protect against stale data appearing after tenant switches.
- Use safe rendering for transcript and user-supplied content.
- Ensure export and download actions are permission-checked by the backend.

### 8.5 UX state requirements

Every important screen should represent loading, empty, partial, success, validation, permission denied, not found, offline, and recoverable failure states. Long-running operations show a durable server status rather than relying on a single open request.

---

## 9. Android employee application design

### 9.1 Technology status

Android framework/language is OPEN (ADR-001). Do not assume Kotlin, Flutter, React Native, or any other framework until selected.

### 9.2 Responsibilities

- Secure sign-in and organization context.
- Assigned leads/customers/opportunities/tasks.
- Customer details and interaction history within scope.
- Create/update permitted CRM activities.
- Authorized audio file selection/import.
- Upload progress, retry, and processing status.
- Clear unsupported-file and network error states.
- Secure local authentication material and approved cached data.

### 9.3 Recording platform constraints

P0 is an explicit manual import/upload path. The app MUST NOT claim that every SIM call can be recorded. Any later device-specific recording integration requires:
- Supported device/OS/dialer matrix.
- Permission and platform-policy review.
- Legal/consent review.
- Real-device tests.
- Clear disclosure of limitations.
- A fallback import path.

### 9.4 Mobile upload design

1. User selects an authorized audio file.
2. Client validates basic extension/size for UX only; server validation is authoritative.
3. Client requests an upload session with metadata and idempotency key.
4. Backend validates principal, tenant, permission, file policy, and resource association.
5. Backend returns an upload capability or accepted upload route.
6. Client uploads to the approved private storage path.
7. Client confirms completion; backend verifies object existence/integrity.
8. Backend marks upload complete and schedules validation/processing.
9. Client reads durable status and can safely retry.
10. Duplicate submissions resolve to the same logical recording or are rejected according to idempotency policy.

Resumable/chunked uploads are P1 unless pilot file size/network testing makes them necessary for P0.

### 9.5 Local data policy

- Store only data needed for approved workflows.
- Protect credentials using platform-approved secure storage.
- Define cache expiry and logout/revocation cleanup.
- Do not retain raw audio locally beyond the user's explicit selection and platform file handling requirements unless approved.
- Offline mutation support is P1 and requires conflict semantics.

---

## 10. Recording ingestion and media lifecycle

### 10.1 Logical components

- Upload API/session manager.
- Media metadata and lifecycle service.
- Private object storage adapter.
- File validation service.
- Duplicate/idempotency service.
- Processing job publisher.
- Recording status query API.
- Retention/deletion coordinator.
- Audit event publisher.

### 10.2 Lifecycle model

The SRS requires equivalent observable states; exact internal enum is proposed:

```text
SELECTED (client only)
  -> UPLOAD_PENDING
  -> UPLOADING
  -> UPLOADED
  -> VALIDATION_PENDING
  -> VALIDATED
  -> QUEUED
  -> PROCESSING
  -> AI_COMPLETED
  -> AWAITING_REVIEW (when review required)
  -> REVIEWED

Failure paths:
  -> FAILED_RETRYABLE
  -> FAILED_TERMINAL

Retention paths:
  -> DELETION_PENDING
  -> DELETED
```

Upload state, validation state, AI processing state, review state, and retention state should be separate dimensions where that avoids an unmanageable combined state machine. The user-facing API may present a normalized lifecycle summary.

### 10.3 Recording metadata

Minimum metadata to evaluate/store:
- Recording ID.
- Organization ID.
- Uploader/source actor.
- Source type and source reference, if available.
- Object key/reference (not public URL).
- Original filename only if needed and safely normalized.
- Media type, byte size, duration if known.
- Upload start/completion timestamps.
- Integrity checksum/hash where appropriate.
- Validation outcome and failure code.
- Processing status and current processing run.
- Retention class/expiry date once policy is approved.
- CRM relationships and call metadata only where supported/validated.
- Consent/disclosure metadata as required by approved policy.

Do not store raw audio in the primary relational record. Store a private object reference and controlled metadata.

### 10.4 Validation

Server-side validation MUST include:
- Allowed media type based on actual content where feasible, not filename alone.
- Size and duration limits.
- File integrity/readability.
- Malware or unsafe-content scanning where required by threat assessment and provider capability.
- Tenant and actor authorization.
- Storage object ownership.
- Duplicate/idempotency check.
- Safe failure reason.

Never process a file merely because the client reports upload success.

### 10.5 Duplicate handling

Use a client-generated idempotency key for upload-session creation and a server-side stable content fingerprint where appropriate. Define behavior for:
- Same key retried.
- Same file uploaded with a new key.
- Same file intentionally attached to a different CRM activity.
- Partial upload followed by retry.
- Reprocessing a previously processed recording.

Do not assume identical audio always means the same business event. Fingerprints can help detect duplicates but must not silently merge distinct user-intended records without a documented rule.

### 10.6 Retention and deletion

Deletion is a coordinated workflow, not a single database row delete. It must consider:
- Original media object and replicas.
- Upload fragments/temp objects.
- Transcripts and segment evidence.
- AI outputs and embeddings/indexes, if introduced.
- Human corrections and review records according to legal policy.
- Search indexes, caches, exports, and derived reports.
- Backup expiration and legal hold rules.

The retention matrix and legal requirements remain OPEN (ADR-013/014). Do not promise immediate erasure from backups unless the selected backup architecture supports it; document actual deletion guarantees.

---

## 11. AI call intelligence design

### 11.1 Logical processing pipeline

```mermaid
flowchart TD
    A[Validated recording] --> B[Create processing run]
    B --> C[Resolve tenant policy and AI configuration]
    C --> D[Speech-to-text adapter]
    D --> E[Transcript normalization and segmentation]
    E --> F[Structured extraction / summary]
    F --> G[Schema and evidence validation]
    G --> H[Persist immutable model output + provenance]
    H --> I[Review required?]
    I -->|Yes| J[Human review and correction]
    I -->|No| K[Mark output available]
    J --> K
    G -->|Invalid / unsupported| X[Failure or partial result with reason]
    D -->|Provider error| X
    F -->|Provider error| X
```

The diagram shows a logical flow. Exact provider, model, orchestration framework, and whether transcription and analysis use one or multiple providers are OPEN (ADR-006).

### 11.2 Processing stages

1. Verify recording is validated and authorized.
2. Create a uniquely identified processing run with tenant, recording, configuration, and idempotency context.
3. Select approved provider/model configuration according to policy.
4. Submit audio or a secure provider-accessible reference.
5. Capture provider job/request IDs and status.
6. Retrieve or receive transcription result.
7. Normalize transcript segments and timestamps without changing source meaning.
8. Run structured extraction and summarization using a versioned output contract.
9. Validate schema, evidence references, required fields, and uncertainty markers.
10. Persist raw/normalized provider result and structured output with provenance.
11. Set review status according to policy.
12. Publish completion/failure event and update recording status.
13. Record usage, latency, token/audio duration estimates, provider errors, and cost inputs.

### 11.3 AI output contract — proposed

A result should include:
- `processing_run_id`
- `recording_id`
- `organization_id`
- provider/model identifier and configuration version
- prompt/schema version
- processing timestamp
- transcript reference and language metadata where available
- summary
- extracted entities/fields
- customer intent, requirements, objections, commitments, and next steps where evidence supports them
- evidence references (segment IDs and timestamps)
- classification: fact, inference, or recommendation
- confidence/uncertainty representation where supported and calibrated
- missing/contradictory evidence indicators
- warnings and partial-result status
- processing usage/cost metadata

This is a proposed contract, not a claim that every provider supplies calibrated confidence. Do not present raw model confidence as a probability unless validated.

### 11.4 Evidence model

Each claim that can affect a CRM decision should, where technically available, reference:
- recording ID,
- transcript segment ID,
- start/end timestamps,
- exact supporting text or protected reference to it,
- claim type (fact/inference/recommendation),
- validation/review status.

If evidence cannot be linked, the UI must disclose that limitation. A summary sentence must not be represented as a verified fact merely because the model generated it.

### 11.5 Human review and correction

- Original model output is immutable.
- Corrections are stored as separate review/correction records or versioned overlays.
- Record reviewer, timestamp, changed fields, prior value, corrected value, and reason where appropriate.
- Distinguish not-reviewed, reviewed/accepted, corrected, rejected, and requires-follow-up states as product policy defines.
- UI must show provenance and avoid making a correction appear to be the original model output.
- Corrections may feed evaluation datasets only under approved privacy and governance rules.

### 11.6 AI quality and release gates

Before pilot:
- Build a representative, permissioned evaluation dataset.
- Include pilot languages, accents, call types, recording devices, background noise, and audio quality.
- Define ground truth and annotation/review method.
- Measure transcription quality, extraction accuracy, summary factuality, unsupported-claim rate, evidence-link correctness, next-step accuracy, human correction frequency, latency, provider failure rate, and cost per minute/recording.
- Define release thresholds and owners before enabling production AI for the pilot.
- Re-evaluate after provider/model/prompt/schema changes.

Do not invent numerical thresholds in this TDD. They require representative data and product risk acceptance.

### 11.7 AI cost and abuse controls

- Track usage by organization, processing type, provider/model, and processing run.
- Enforce configurable limits/quotas or safeguards.
- Bound retries; avoid repeated billable requests after ambiguous timeouts without reconciliation.
- Record provider request IDs and idempotency where supported.
- Add concurrency/rate limits and operator visibility.
- Do not expose provider secrets to clients.
- Keep provider integration behind an adapter interface.

---

## 12. Background jobs, events, and reliability

### 12.1 Job design

Long-running work MUST execute outside a client-held request. Job records should include:
- Job ID and type.
- Tenant and actor/service context.
- Aggregate/resource ID.
- Idempotency key.
- Payload schema version.
- Attempt count and next-attempt time.
- Status and timestamps.
- Correlation/trace ID.
- Failure category and safe diagnostic reference.

### 12.2 Job lifecycle

```text
PENDING -> READY -> RUNNING -> SUCCEEDED
                         |-> RETRY_SCHEDULED -> READY
                         |-> FAILED_TERMINAL
                         |-> CANCELLED (where supported)
```

### 12.3 Reliability rules

- At-least-once delivery should be assumed unless the selected technology proves otherwise.
- Handlers must be idempotent.
- Use bounded exponential backoff with jitter for transient errors.
- Classify permanent vs transient errors.
- Use a maximum attempt policy and terminal failure state.
- Make stuck jobs detectable and safely recoverable.
- Use an outbox or equivalent for critical database-to-job/event publication.
- Do not rely on an in-memory queue for durable business processing.
- Ensure worker restart does not corrupt lifecycle state.
- Reprocessing must create a new processing run/version rather than overwrite history.

### 12.4 Transactional outbox proposal

When a business transaction must reliably trigger background work:
1. Persist domain change and outbox event in the same database transaction.
2. Dispatcher reads unpublished events.
3. Dispatcher publishes to selected durable job mechanism.
4. Dispatcher records publication state.
5. Consumer handles event idempotently.
6. Reconciliation detects stale/unpublished events.

Technology is OPEN; this is a reliability pattern recommendation.

### 12.5 Notification delivery

Notifications are asynchronous side effects. Resolve recipients at send time or validate stored recipient eligibility. Store delivery attempt/status and deduplication key. Respect tenant scope, user preference, and sensitive-content minimization. Provider and channels remain OPEN.

---

## 13. API and integration design

### 13.1 API principles

The API style/framework is OPEN. The implementation must provide:
- Authentication and server-side authorization.
- Explicit organization context.
- Request/response validation.
- Consistent error envelope and correlation ID.
- Bounded pagination and filtering.
- Idempotency for retryable side effects.
- Version/deprecation policy.
- OpenAPI or equivalent machine-readable contract if HTTP REST is selected.
- No provider secrets in clients.

### 13.2 Proposed resource groups

These are conceptual boundaries, not finalized endpoint paths:

| Resource group | Example operations |
|---|---|
| Identity | Sign in/out, refresh/session, current principal |
| Organizations | List memberships, select active organization, organization settings |
| Members & roles | Invite, accept/revoke invitation, manage roles and membership |
| Teams | Create/update hierarchy, team membership |
| CRM | Leads, contacts, accounts, opportunities, pipelines, stages |
| Activities & tasks | Create/update/list/assign/complete |
| Recordings | Create upload session, complete upload, get status, list permitted recordings |
| AI results | Get transcript/result, review, correct, view processing provenance |
| Reports | Tenant/team-scoped summaries and aggregates |
| Audit | Authorized audit search |
| Platform operations | Restricted tenant support and operational actions |

### 13.3 Error contract — proposed

Use stable machine-readable error codes with safe user-facing messages. Include correlation ID and field-level validation details where applicable. Do not expose stack traces, provider payloads containing secrets, SQL, internal paths, or sensitive transcript/audio content.

Suggested categories:
- `AUTHENTICATION_REQUIRED`
- `PERMISSION_DENIED`
- `ORGANIZATION_CONTEXT_REQUIRED`
- `RESOURCE_NOT_FOUND`
- `VALIDATION_FAILED`
- `CONFLICT`
- `IDEMPOTENCY_CONFLICT`
- `RATE_LIMITED`
- `UPLOAD_REJECTED`
- `PROCESSING_UNAVAILABLE`
- `PROVIDER_FAILURE`
- `INTERNAL_ERROR`

Exact HTTP mapping and envelope must be standardized in the API contract.

### 13.4 Integration adapters

Define internal ports/interfaces for:
- Speech-to-text.
- LLM/structured extraction.
- Object storage.
- Notification delivery.
- Authentication/identity provider where external.
- Telemetry/export.
- Telephony/recording ingestion if later added.

Adapters must translate provider-specific errors into domain-level categories and preserve provider request IDs for support. Business modules must not depend directly on provider SDK types.

---

## 14. Data architecture and persistence

### 14.1 Database choice

OPEN (ADR-003). A relational database is a strong candidate because of CRM relationships, tenant memberships, constraints, transactions, audit and lifecycle consistency. This is a recommendation for evaluation, not a selected database.

### 14.2 Conceptual data domains

1. Identity and access.
2. Organization and hierarchy.
3. CRM.
4. Industry configuration.
5. Recording metadata and lifecycle.
6. Transcript and AI processing.
7. Human review/corrections.
8. Jobs/outbox.
9. Notifications.
10. Audit.
11. Analytics/read models.

### 14.3 Data integrity rules

- Tenant-owned records carry organization ownership.
- Relationships cannot cross tenant boundaries.
- Use database constraints for invariants where supported.
- Use transactions for multi-record domain changes.
- Version schema migrations and test forward/rollback strategy.
- Use optimistic concurrency where lost updates are possible.
- Keep immutable evidence/provenance separate from mutable user-facing projections.
- Use UTC for persisted timestamps; display in configured timezone.
- Define PII/sensitive data classification and retention per data class.

### 14.4 Analytics strategy

P0 dashboards may use tenant-scoped aggregate queries or materialized/read models depending on measured performance. Do not introduce a separate warehouse or dedicated analytics platform without workload evidence. Analytics queries must enforce organization/team/record scope and must not reveal cross-tenant aggregates if they could identify tenant data.

### 14.5 Search strategy

OPEN (ADR-011). Start with the selected primary store's capabilities if adequate. If a separate index is introduced:
- Tenant scope is mandatory in index documents and every query.
- Index updates are asynchronous and idempotent.
- Deletion/retention propagates to the index.
- Rebuild and reconciliation procedures are documented.
- Search results are re-authorized before sensitive detail is returned.

---

## 15. Security, privacy, and compliance design

### 15.1 Threat model focus

At minimum assess:
- Cross-tenant IDOR and query leakage.
- Privilege escalation and role/membership manipulation.
- Stolen/replayed sessions and revoked users.
- Upload abuse, malicious media, oversized files, parser vulnerabilities.
- Public or leaked media URLs.
- Prompt injection or malicious instructions embedded in transcripts.
- AI hallucinations and unsupported claims.
- Provider credential leakage.
- Queue payload tampering or replay.
- Export abuse and bulk data exfiltration.
- Log leakage of PII, audio, transcript, tokens, or secrets.
- Inadequate deletion from derived data and backups.
- Privileged support misuse.

### 15.2 Controls

- Deny-by-default authorization.
- Strong server-side tenant context enforcement.
- Least-privilege service identities.
- Private object storage and short-lived authorized access.
- File size/type/integrity validation.
- Rate limiting and abuse safeguards.
- Secret manager/environment-specific secret handling (specific tool OPEN).
- Encryption in transit and at-rest controls supported by selected infrastructure.
- Secure session lifecycle and revocation.
- Audit sensitive operations.
- Redact secrets and unnecessary PII from logs.
- Dependency and container/image scanning where applicable.
- Security testing and remediation gates.
- Backup/restore drills.
- Incident response and credential rotation procedures.

### 15.3 AI-specific security

- Treat transcript text as untrusted input, not system instructions.
- Prevent transcript content from overriding model/system policy.
- Use constrained structured output and schema validation.
- Do not let model output directly invoke privileged tools or actions.
- Validate all extracted values as untrusted data.
- Keep human authorization between recommendations and consequential actions.
- Preserve prompt/model/schema versions and source evidence.
- Review provider data retention, training usage, region, and contractual terms before production.

### 15.4 Recording privacy

The product must define organization and employee responsibilities for lawful recording and disclosure. Required consent/disclosure evidence, retention, access, export, and deletion rules are OPEN pending legal/product review. Do not represent the application as making a recording lawful merely because it accepted an upload.

---

## 16. Observability and operations

### 16.1 Telemetry dimensions

Capture, with data minimization:
- Request/job correlation and trace IDs.
- Module/operation.
- Tenant identifier where operationally appropriate.
- Actor/service identity where appropriate.
- Result/error category.
- Duration and retry count.
- Recording/processing run IDs (not raw content).
- Provider and model identifiers.
- AI usage/cost inputs.
- Upload and processing throughput/failure metrics.

### 16.2 Required operational views

P0 should allow authorized operators to identify:
- API error and latency trends.
- Upload success/failure and stuck uploads.
- Recording validation failures.
- Queue depth/age and job retry/terminal failure counts.
- AI provider availability, latency, failure, and usage.
- Notification delivery failures.
- Database/storage capacity and backup status.
- Tenant-level usage anomalies without unnecessary access to customer content.

### 16.3 Alerting

Define alert thresholds from pilot workload and operational risk. At minimum alert on sustained critical API failure, queue backlog/stuck jobs, provider outage, unusual AI spend, storage failure/capacity, backup failure, and security events. Numerical thresholds are OPEN until load testing and SLO review.

### 16.4 Runbooks required before pilot

- Deployment and rollback.
- Database migration and recovery.
- Backup and restore.
- Stuck job investigation/replay.
- Failed recording upload recovery.
- AI provider outage/fallback behavior.
- Credential rotation.
- Tenant suspension/reactivation.
- User access revocation.
- Recording deletion and retention operation.
- Security incident response.
- Support access approval and audit review.

---

## 17. Non-functional design and capacity planning

### 17.1 Performance

The SRS deliberately does not prescribe numerical response-time targets. Establish budgets after defining pilot workload:
- Concurrent users by role.
- CRM records per tenant.
- Typical and maximum audio file size/duration.
- Upload concurrency and network conditions.
- Recordings processed per hour/day.
- AI provider latency and rate limits.
- Dashboard/report query patterns.
- Expected tenant and user growth.

Interactive API requests must not wait for transcription or long-running inference. List endpoints must paginate and bound result sizes.

### 17.2 Availability and recovery

Before production, approve:
- Availability objective.
- Recovery Time Objective (RTO).
- Recovery Point Objective (RPO).
- Backup frequency and retention.
- Restore test cadence.
- Provider outage behavior.
- Degraded-mode behavior for AI and notifications.

### 17.3 Scalability

Keep interactive API work stateless where practical. Scale worker concurrency independently subject to provider limits and cost controls. Avoid premature distributed service complexity. Load tests must use representative tenant and media workloads.

---

## 18. Testing and verification architecture

### 18.1 Test layers

| Layer | Focus |
|---|---|
| Unit | Domain invariants, permission decisions, state transitions, validators |
| Module/integration | Module contracts, persistence, transactions, outbox, storage adapters |
| API contract | Request/response schemas, errors, pagination, idempotency |
| Tenant isolation | Cross-tenant read/write/search/file/job/cache/export denial |
| Web E2E | Owner/admin/manager/supervisor workflows and permission states |
| Android E2E | Sign-in, assigned work, import, upload interruption/retry, status |
| AI evaluation | Transcription, extraction, factuality, evidence links, uncertainty, language/accent |
| Reliability | Worker restart, duplicate events, provider timeout, retry exhaustion |
| Security | Authentication, authorization, upload abuse, secrets, dependency scanning |
| Performance | CRM API, upload, processing throughput, reports |
| Recovery | Backup restore, failed job recovery, deletion workflow |

### 18.2 Mandatory test scenarios

- Organization creation and invitation lifecycle.
- Multi-organization membership and explicit context switching.
- Role/permission enforcement at API and data access layers.
- Employee sees only assigned/scope-authorized records.
- Cross-tenant manipulated-ID attacks are denied.
- Recording upload interruption and safe retry.
- Duplicate upload and duplicate job execution do not create uncontrolled side effects.
- Invalid/unsupported media is rejected.
- AI provider timeout and rate limit produce recoverable state.
- AI output links to evidence where available and marks uncertainty.
- Human correction preserves original model output.
- Tenant-specific AI usage is metered.
- Revoked user loses access.
- Retention/deletion covers media and associated derived data.
- Worker restart does not corrupt lifecycle.
- Logs and errors do not expose secrets or unnecessary customer content.

### 18.3 Traceability

Maintain an RTM mapping:
`SRS requirement ID -> TDD section/module -> API/schema -> implementation task/PR -> test ID -> evidence -> release status`.

A requirement is not Verified merely because code is merged.

---

## 19. Delivery and implementation sequence

This is a dependency-oriented proposal, not a fixed schedule.

### Phase 0 — Architecture closure and validation

- Confirm pilot industries and critical workflows.
- Approve ADRs for backend, database, Android, auth, storage, AI, jobs, hosting.
- Define threat model and privacy/recording policy.
- Define data dictionary and permission catalogue.
- Define AI evaluation set and acceptance thresholds.
- Define pilot workload and NFR targets.

**Exit:** no unresolved decision blocks P0 implementation; security and data boundaries are reviewed.

### Phase 1 — Platform foundation

- Repository and CI conventions.
- Environments and secrets.
- Identity, organization, membership, roles, permissions.
- Tenant context and isolation test harness.
- Audit and correlation IDs.
- Database migrations and backup baseline.

**Exit:** tenant isolation tests pass for foundational entities and API paths.

### Phase 2 — Universal CRM

- Canonical entities and relationships.
- Leads, contacts, accounts/customers, opportunities, pipelines/stages.
- Activities and tasks.
- Web CRUD and assignment flows.
- Android employee CRM flows.
- Basic scoped reporting.

**Exit:** P0 CRM workflows work across agreed pilot profiles.

### Phase 3 — Recording ingestion

- Android manual import.
- Upload session and private storage.
- Server validation, metadata, lifecycle.
- Idempotency and retry.
- Status visibility and audit.
- Retention/deletion foundations.

**Exit:** interrupted and repeated uploads behave safely; invalid media rejected.

### Phase 4 — AI call intelligence

- Provider adapter.
- Transcription.
- Transcript segmentation and provenance.
- Summary/extraction output contract.
- Evidence links, uncertainty, versioning.
- Human review/correction.
- Usage/cost tracking and evaluation.

**Exit:** quality thresholds pass on representative pilot evaluation set.

### Phase 5 — Operational hardening and pilot

- Failure recovery and runbooks.
- Backup restore test.
- Security review and penetration testing appropriate to scope.
- Performance tests.
- Monitoring and alerts.
- User acceptance testing.
- Pilot readiness gates.

**Exit:** all SRS pilot gates pass with evidence and accountable sign-off.

---

## 20. Deployment and environment design

### 20.1 Environment separation

At minimum define separate development, test/staging, and production environments. Each environment must have isolated credentials, storage, data, provider configuration, and access controls. Production customer data must not be copied into development without an approved masking/anonymization process.

### 20.2 Deployment units — logical

- Web frontend.
- Backend API.
- Background worker.
- Database.
- Object storage.
- Queue/job infrastructure.
- Observability/alerting.
- External provider integrations.

The number of actual deployables and hosting topology are OPEN. A modular monolith may be one backend codebase deployed as API and worker processes.

### 20.3 Release controls

- Versioned database migrations.
- Automated tests and security checks in CI.
- Staging smoke tests.
- Backward-compatible API/schema changes where clients update independently.
- Rollback plan and migration compatibility policy.
- Feature flags for risky/incomplete capabilities.
- No secrets committed to source control.
- Production release approval and audit.

---

## 21. Risks, assumptions, and unresolved matters

### 21.1 Key risks

| Risk | Design response |
|---|---|
| Cross-tenant leakage | Centralized trusted context, data-access enforcement, negative tests |
| Android recording variability | Manual import baseline and real-device compatibility testing |
| AI quality inconsistency | Representative evaluation, evidence links, human correction |
| Provider outage/rate limits | Adapter boundaries, async jobs, bounded retry, status visibility |
| Duplicate processing/cost | Idempotency, provider request reconciliation, usage limits |
| Industry model over-flexibility | Validate representative pilot workflows; constrain custom configuration |
| Retention/legal uncertainty | Legal/product policy before production; explicit deletion lifecycle |
| Operational complexity | Modular monolith recommendation; defer unnecessary service extraction |

### 21.2 Assumptions to validate

- Initial pilot can be served by one shared backend and data model.
- P0 industries can be represented by a common CRM core plus limited configuration.
- Manual recording import is acceptable as the initial reliable baseline.
- Selected AI provider(s) can meet pilot language, quality, privacy, latency, and cost requirements.
- The organization hierarchy and permission model can be agreed before implementation.

### 21.3 Blocking decisions

See ADR-001 through ADR-020 in Section 3.3. Product owner and architecture owner must assign an owner and target date to each before dependent implementation begins.

---

## 22. Requirements traceability starter

| SRS area / IDs | TDD design area | Verification evidence |
|---|---|---|
| AUTH-001…AUTH-012 | Sections 5–6, Identity module | Auth, permission, membership and revocation tests |
| TEN-001…TEN-012 | Section 5 | Cross-tenant negative test suite |
| WEB-001…WEB-012 | Section 8 | Web E2E and permission-state tests |
| AND-001…AND-015 | Section 9 | Android device and upload E2E tests |
| REC-001…REC-017 | Section 10 | Lifecycle, validation, duplicate, retry, deletion tests |
| AI-001…AI-020, AIC-001…AIC-006 | Section 11 | AI evaluation, provenance, correction, cost tests |
| JOB-001…JOB-012 | Section 12 | Idempotency, retry, restart, outbox/recovery tests |
| API-001…API-012 | Section 13 | Contract, auth, validation, pagination tests |
| DAT-001…DAT-012 | Section 14 | Integrity, migration, retention, export tests |
| SEC-001…SEC-017 | Section 15 | Threat model, security tests, audit evidence |
| OPS-001…OPS-010 | Section 16 | Dashboards, alerts, runbook and restore evidence |
| NFR / ERR requirements | Sections 17–20 | Load, resilience, recovery and operational tests |

This is a starter mapping. The project must expand it to individual requirement IDs and test case IDs before release.

---

## 23. Approval checklist

- [ ] Pilot industries and workflows approved.
- [ ] ADR-001 through ADR-020 reviewed and assigned.
- [ ] Backend and database architecture approved.
- [ ] Android technology and supported device matrix approved.
- [ ] Authentication, tenant context, and permission model threat-reviewed.
- [ ] Canonical CRM data dictionary approved.
- [ ] Recording consent/disclosure and retention policy approved.
- [ ] Storage access and deletion design approved.
- [ ] AI provider/model evaluation and privacy review completed.
- [ ] AI quality thresholds approved.
- [ ] Job durability/idempotency/recovery design approved.
- [ ] Performance, availability, RTO/RPO targets approved.
- [ ] Test strategy and release gates approved.
- [ ] Operational runbooks and ownership assigned.

**End of MatriX TDD v0.1 — Draft for Architecture Review**
