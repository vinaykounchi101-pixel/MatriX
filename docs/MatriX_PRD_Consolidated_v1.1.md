# MatriX — Product Requirements Document

**Version:** 1.1 (revised consolidated baseline)  
**Date:** 8 December 2026  
**Product:** Universal multi-industry CRM and AI call intelligence  
**Status:** Revised product baseline for discovery, pilot planning, and implementation scoping

> **Document purpose.** Define what MatriX enables and why. Product requirements are technology-neutral except for the confirmed frontend decision. Detailed architecture, schemas, provider contracts, model selection, and implementation design belong in the TDD.

## Document guide

1. Product direction and decision labels
2. Problem, goals, non-goals, personas, and market discovery
3. Scope, release priorities, and pilot segment
4. Authoritative requirements register
5. Requirement specifications and acceptance criteria
6. Journeys and shared business rules
7. Experience, data, integration, AI, privacy, and operational impacts
8. Non-functional requirements and proposed pilot targets
9. Validation plan, success measures, and pilot exit criteria
10. Roadmap, dependencies, risks, open decisions, and traceability

### Decision labels

- **Confirmed:** explicitly approved in the MatriX project context or this owner brief.
- **Assumption:** planning premise that needs validation.
- **Recommendation:** proposed product behavior for approval or pilot validation.
- **Open:** unresolved decision; not a launch commitment.

## 1. Product direction

### Vision

MatriX connects customer relationships, conversations, and follow-up work in a configurable CRM with AI call intelligence. It helps teams maintain reliable customer context, act on commitments, and learn from conversations without treating uncertain AI output or inaccessible recordings as facts.

### Confirmed product decisions and constraints

| Decision | Status |
|---|---|
| Product identity is MatriX: a universal CRM plus AI call intelligence, not a sales-only product. | Confirmed |
| India-first market; Android-first employee experience; web-first management dashboard. | Confirmed |
| Next.js and TypeScript frontend. Other stack choices remain unconfirmed. | Confirmed / Open |
| Tenant isolation; configurable organization hierarchy and roles. | Confirmed |
| Manual recording import/synchronization is the baseline. No promise of universal SIM recording or OS bypass. | Confirmed |
| Preserve privacy, explicit authorization/consent, and user-visible recording limitations. | Confirmed |
| Customer monetization and billing are deferred; internal usage/cost controls may support safe operation. | Confirmed |
| No sales-only assumptions or unconfirmed vendor/stack choices are approved for MatriX. | Confirmed constraint |

### Problem and goals

Businesses often separate CRM context from conversations. Notes are inconsistent, calls may not have accessible recordings, follow-ups are missed, and managers may mistake activity or recording coverage for performance. MatriX should:

- Give employees a practical daily workspace for customers, calls, and next steps.
- Provide a usable CRM foundation across industries through configurable common entities, fields, pipelines, and workflows.
- Process only recordings that are lawfully and technically available through authorized sources, with manual import as baseline.
- Make AI claims inspectable, confidence-aware, correctable, and distinguishable from explicitly stated facts.
- Give managers evidence-based operational visibility and fair coaching tools.
- Protect tenant data with least privilege, auditability, retention, deletion, and failure recovery.
- Validate initial segments and workflows through discovery and pilots before claiming universal market fit.

### Non-goals for initial release

- Universal Android SIM recording, bypassing device/OS restrictions, or requiring MatriX to replace the dialer.
- In-app VoIP, broad cloud-telephony catalogs, or integrations with every CRM/provider.
- Subscription, payment, pricing, or customer billing features.
- Full ERP, HRIS, marketing automation, ticketing, or industry-specific suite depth for every vertical.
- Autonomous external messaging or consequential CRM changes without organization policy and required approval.
- Treating AI as a legal, compliance, employment, or final performance decision-maker.
- Selecting an unconfirmed backend, database, cloud, AI model/vendor, speech provider, or payment/email provider.

## 2. Market, users, and organization model

### Target market and discovery

India is the first market. Universal CRM is a long-term direction, not validated proof that one initial product configuration fits every industry. Candidate discovery segments include professional services, real estate, education, financial services, insurance, retail, automotive, B2B sales, and customer operations. These are hypotheses only.

**Market discovery plan (recommendation):**

1. Interview representative owners/admins, managers, and frontline employees in at least three candidate segments; document current CRM, call, follow-up, consent, and reporting workflows.
2. Observe real workflows and artifacts (with permission), including call-source/device constraints and exceptions. Separate observed evidence from interview opinion.
3. Rank segments using problem frequency/severity, willingness to pilot, access to representative devices/data, workflow commonality, privacy feasibility, and implementation burden. Do not invent numerical scores before research.
4. Select one primary pilot segment and one comparison segment only after findings are reviewed. Record exclusions and why the segment is representative enough for a pilot.
5. Validate the same core CRM entities with each segment. Industry templates are hypotheses until tested; retain configuration rather than hardcoding a vertical.

### Personas

| Persona | Need |
|---|---|
| Owner / organization admin | Configure workspace, hierarchy, policies, people, integrations, and retention. |
| Custom-role administrator | Delegate work without gaining permissions beyond their grant. |
| Manager / team lead | Understand team work, review evidence, coach fairly, and unblock follow-ups. |
| Employee / agent | Manage a daily customer queue, capture context, and complete next actions. |
| Analyst | Build scoped, clearly defined reports and export only when authorized. |
| Platform operator / Super Admin | Operate service health without routine tenant content access. |
| Integration/system actor | Perform named, scoped, idempotent exchanges and expose execution outcomes. |

### Tenant, hierarchy, roles

A tenant is one isolated organization workspace. Organizations may configure business units, regions, branches, teams, and reporting lines. Permissions are explicit and scoped (self, assigned, team, hierarchy, or organization); role labels do not themselves grant access. An actor cannot delegate a permission or scope they do not hold. Super Admin access to tenant content is exceptional, reason-coded, approved, time-limited, and audited. A person may have multiple authorized roles/teams subject to scope and deny rules.

## 3. Scope and priorities

| Priority | Meaning |
|---|---|
| P0 | Minimum safe and useful first release; required for core workflow or privacy/security integrity. |
| P1 | Early post-launch capability that improves adoption, observability, differentiation, or scale. |
| P2 | Advanced capability dependent on validated use, ecosystem readiness, or later product decisions. |

### P0 launch boundary

Organization onboarding and configurable hierarchy/RBAC; Android setup and compatibility diagnostics; manual recording import and recovery; core CRM with **contacts, leads, companies/accounts, opportunities/deals, activities, configurable pipelines, ownership, and history**; evidence-linked AI transcription/summary with field-level uncertainty and human correction; manual tasks/follow-up; basic scoped analytics with incomplete-data states; secure tenant isolation; audit, retention/deletion lifecycle; operational processing states and usage safeguards; web management dashboard and Android employee workspace.

**Cloud telephony resolution:** P0 does not require a cloud-telephony provider integration or vendor. The product must remain usable with manual import and authorized supported-device sync. A provider connector is P0 only if selected as a necessary pilot source; the named provider, event coverage, credentials, and test evidence must be approved before that pilot commitment. Provider breadth, generalized APIs/webhooks, and additional provider integrations are P1/P2. This supersedes ambiguous wording in v1.0 that made a provider path both mandatory P0 and pilot-gated.

### P1 and P2 boundary

- **P1:** recording health centre beyond baseline diagnostics; configurable internal workflow automation with execution history; follow-up sequences; employee correction/appeal workflow; fair scorecards/coaching; expanded analytics and exports; industry templates/self-service configuration; API/webhook framework and approved integrations; organization AI usage/cost transparency; WhatsApp Business integration only after product, policy, legal, and provider approval.
- **P2:** broad provider ecosystem, advanced forecasting, richer AI recommendations, deep HR/calendar/accounting/ERP integrations, human-to-AI handoff, advanced autonomous actions under explicit organization policy, advanced territory planning, international rollout, and commercial packaging after owner decision.

## 4. Authoritative requirements register

This is the only authoritative register. IDs not listed here are retired; they must not appear as active traceability targets. Full specifications for materially changed/new requirements appear in Section 5. Retained requirements not expanded there are normative in the register and shared rules below. Traceability is one-to-one by listed IDs and story IDs.

| ID | Pri. | Requirement outcome | Story |
|---|---:|---|---|
| ADM-001 | P0 | Tenant lifecycle, accountable owner, exceptional audited platform support access | US-01 |
| ADM-002 | P0 | Organization setup, verified membership, invitations, locale and defaults | US-01 |
| ADM-003 | P0 | Employee creation and bulk import with validation and row outcomes | US-01 |
| ORG-001 | P0 | Configurable hierarchy and reporting relationships | US-01 |
| SEC-001 | P0 | Explicit permission/scope roles, no privilege escalation, sensitive action controls | US-01 |
| MOB-001 | P0 | Android setup explains capability, permissions, limitations, and authorization | US-02 |
| REC-001 | P0 | Authorized manual import, supported formats, bulk selection, duplicate outcome | US-02 |
| REC-002 | P0 | Resumable/retryable uploads and actionable terminal processing states | US-02 |
| REC-003 | P0 | Recording health diagnostics and uncertainty-aware call/record matching | US-02 |
| REC-004 | P0 | Recording lifecycle, access revocation, retention, deletion of derivatives | US-02 |
| CRM-001 | P0 | Complete core CRM entities: contacts, leads, companies/accounts, opportunities | US-03 |
| CRM-002 | P0 | Configurable pipelines, fields, ownership, stage/value/lost reason/history | US-03 |
| CRM-003 | P0 | Customer timeline, activities, tasks, search, import, duplicate review/merge | US-03 |
| AI-001 | P0 | Eligible audio transcription and evidence-linked summaries | US-04 |
| AI-002 | P0 | Field-level confidence, fact-vs-inference labeling, uncertainty thresholds | US-04 |
| AI-003 | P0 | Human correction with provenance and employee review/appeal | US-04 |
| AI-004 | P0 | Simple assistive defaults; org-configurable autonomy principle and approval gates | US-04 |
| CRM-004 | P0 | Manual and accepted AI-suggested follow-up tasks with owner/due-date semantics | US-05 |
| WF-001 | P1 | Configurable follow-up sequences with response/convert/opt-out stop rules | US-05 |
| WF-002 | P1 | Workflow execution history, idempotency, retries, failure visibility | US-05 |
| AN-001 | P0 | Scoped operational and CRM dashboards with metric definitions and freshness | US-06 |
| AN-002 | P1 | Revenue/operational analytics, forecasting, filters, authorized exports | US-06 |
| AN-003 | P0 | Explicit incomplete/unavailable/zero/estimated data states | US-06 |
| COACH-001 | P1 | Evidence-based scorecards with fair evaluation and insufficient-evidence rules | US-07 |
| COACH-002 | P1 | Employee-facing coaching visibility, correction/appeal, response and resolution | US-07 |
| INT-001 | P1 | Scoped APIs/webhooks, idempotency, integration logs, authorization/retry controls | US-08 |
| INT-002 | P1 | Approved cloud telephony path when selected; no provider breadth commitment | US-08 |
| INT-003 | P1 | WhatsApp Business only after explicit approval, policy-compliant consent and stops | US-08 |
| CFG-001 | P1 | Self-service configurable industry templates, fields, pipelines, questions, scorecards | US-09 |
| OPS-001 | P0 | Queues, retries, monitoring, processing observability, capacity safeguards | US-10 |
| OPS-002 | P1 | Authorized AI usage/cost transparency and thresholds; no customer billing | US-10 |
| OPS-003 | P1 | Backup/recovery objectives and disaster recovery readiness, to be ratified in TDD | US-10 |
| GOV-001 | P0 | Tenant isolation and least privilege across all product/data surfaces | US-11 |
| GOV-002 | P0 | Notices/authorization, retention, export, correction, deletion and audit lifecycle | US-11 |
| GOV-003 | P0 | Privacy-aware operational audit and exceptional support access | US-11 |
| UX-001 | P0 | Unified employee daily workspace and web-first management experience | US-12 |
| UX-002 | P2 | Human-to-AI handoff as a later, explicitly governed capability | US-12 |
| DISC-001 | P0 | Discovery and pilot segment validation before universal-fit claims | US-13 |
| NFR-001 | P0 | Measurable performance, availability, reliability, accessibility, compatibility, integrity | US-14 |

## 5. Requirement specifications

Each specification gives rationale, actors/story, behavior, rules, Given/When/Then acceptance, dependencies, permission/security implications, failure handling, impact, and validation. The product does not prescribe implementation technology. “Schema/API/UI impact” describes product-level data and contract needs, not a database or endpoint design.

### ADM-001/002/003, ORG-001, SEC-001 — Organization and access foundation (P0)

- **Rationale:** Businesses need an isolated workspace matching their structure; broad roles and undocumented admin access create material privacy and privilege risks.
- **Actors/story:** Owner/admin, employee, custom-role admin, Platform Super Admin. As an organization admin, I configure people, structure, and access so work is scoped correctly.
- **Functional requirements:** Create/suspend/close tenant lifecycle; verified invitation and membership; manual and CSV/Excel employee intake with preview, validation, row-level result; configurable branch/team/reporting hierarchy; predefined and custom roles composed from explicit permissions and scopes; protected owner transfer; exceptional Super Admin access reason, approval, scope, expiry, audit.
- **Business rules:** Self-registration never joins an existing tenant without authorization. Admins may only grant permissions/scopes they hold. Unassigned users do not silently enter a team report. Role changes apply to subsequent reads/actions and are auditable.
- **Acceptance:** Given an admin imports rows with errors, when previewed, then valid and invalid rows are individually identified before commit. Given the admin grants a permission above their grant, when saved, then the change is rejected and logged. Given support needs tenant content, when exceptional access is not approved or has expired, then content remains inaccessible.
- **Dependencies:** Identity verification, tenant model, permission catalogue, hierarchy configuration, audit.
- **Permissions/security:** Separate membership, role, hierarchy, export, audio, privacy, and support-access permissions; prevent cross-tenant lookup leaks.
- **Failure handling:** Invalid rows remain reviewable; partial import reports exactly committed/skipped rows; failed role/hierarchy changes do not leave partial privilege state; expired support access is revoked.
- **Impact:** Schema needs tenant, membership, hierarchy, role, permission, invitation, import-job, and audit concepts. APIs need scoped admin/import operations and row outcomes. UI needs setup, import preview, effective-scope display, and support-access status. Security review covers escalation, stale sessions, and tenant boundary.
- **Validation:** Permission-matrix tests, import fixtures with malformed/duplicate rows, hierarchy scope checks, audit inspection, and usability review with admins.

### MOB-001, REC-001/002/003/004 — Recording access, health, and recovery (P0)

- **Rationale:** Device differences, interrupted transfer, duplicates, poor audio, and uncertain matching can silently lose evidence or create false customer records.
- **Actors/story:** Employee, manager, organization admin, operations. As an employee, I need to know whether a recording is accessible and recover failed imports without assuming all calls are recordable.
- **Functional requirements:** Android onboarding explains request/purpose and variable availability; assess supported exposure; explicit authorization and revocation; manual import baseline; accept approved common audio formats (exact format matrix is an open TDD/product validation); select multiple files; progress, pause/resume where technically supported, retry, queue status, integrity/format validation; duplicate detection with link to existing item; match suggestions with evidence and manual correction; diagnostics show permission, source/sync time, queue, last success/failure, storage/network constraints, unsupported state; distinguish audio upload, transcription, analysis, and matching status.
- **Business rules:** No universal SIM recording promise, silent background access beyond authorization, or OS restriction bypass. No recording match is treated as certain without sufficient evidence. A retry must not duplicate downstream tasks or AI processing. User-cancelled and policy-blocked items are distinct from system failure.
- **Acceptance:** Given a device does not expose recordings, when setup completes, then MatriX states that sync is unavailable and offers manual import. Given a bulk upload is interrupted, when connectivity returns, then each item resumes or presents an actionable retry without duplicate processing. Given a suspected duplicate is selected, when detected, then the user sees the existing item and the new job is not duplicated. Given call-match evidence is weak, then the item remains unlinked or pending review.
- **Dependencies:** Android/device compatibility assessment, file validation, storage/processing service, authorization/consent policy, audit and deletion lifecycle.
- **Permissions/security:** Recording import/view/playback/delete permissions are distinct; protect audio and temporary access links; record consent/authorization context and access audit.
- **Failure handling:** Recoverable transport errors retry safely; permanent unsupported/corrupt/oversize errors explain action; expired authorization halts new sync; queue backlog and repeated failure are visible to user/admin; no silent disappearance.
- **Impact:** Data concepts for source, authorization, upload session, checksum/fingerprint, state transitions, match evidence, retention, and derived artifact lineage. APIs/events need idempotent upload/session and status contracts. UI includes a Recording Health Centre and employee diagnostic view. AI pipeline must accept reprocessing only where allowed and preserve lineage.
- **Validation:** Device matrix across Android versions/OEMs and supported sources; interrupted upload, duplicate, corrupt file, permission revoke, no-network, ambiguous matching, delete/restore-from-backup scenario checks. Measure terminal-state rate by source/device cohort.

### CRM-001/002/003 — Core universal CRM (P0)

- **Rationale:** A lead-only model does not support a universal CRM or trace relationships through accounts, opportunities, activity, and outcomes.
- **Actors/story:** Employee, manager, admin, analyst. As an employee, I manage a customer and its opportunity through a configurable pipeline so conversations lead to owned work.
- **Functional requirements:** Core entities are contact/person, lead/prospect, company/account, opportunity/deal, activity/call, task, note, and pipeline/stage. Support relationships, owner/assignment, source, status, next action, timestamps, stage history, opportunity value/currency where configured, close date, won/lost outcome and lost reason. Search and scoped list/detail; configurable fields and stage labels; CSV import/export when authorized; likely duplicate detection with review and merge preserving provenance/history; customer timeline combines permitted calls, notes, tasks, stage/owner changes. P0 supports a usable default pipeline and organization customization of fields/stages, without industry template marketplace requirement.
- **Business rules:** Required fields and stage transitions are organization-configurable within safe defaults. No AI-inferred value becomes verified CRM fact without configured review. Merge is reversible or otherwise recoverable per defined retention period (duration open); merge records lineage. Currency, amount, and missing fields are never fabricated.
- **Acceptance:** Given a company has multiple contacts and opportunities, when an employee opens it, then authorized related records and timeline are visible. Given an opportunity is moved to a configured stage, when saved, then actor/time/old and new stage are retained. Given possible duplicates are imported, when previewed, then MatriX proposes a review and never silently merges. Given a loss is recorded, when the stage requires a reason, then the user must select or enter one before completion.
- **Dependencies:** Tenant/access foundation, field/pipeline configuration, import, activity and task model, audit.
- **Permissions/security:** Field/entity actions and record scopes are enforced in search, reports, API, exports, and background jobs; sensitive fields may have narrower scopes.
- **Failure handling:** Validation errors identify field/record; partial imports return row-level outcome; conflicting concurrent updates are surfaced; failed merge leaves source records unchanged.
- **Impact:** Product schema must support relationships, configurable field definitions, pipeline versions, ownership and history, merge lineage, and imports. APIs/UI need common CRUD/search/import semantics and configurable forms/boards. Analytics depends on stable definitions of stage, value, source, and outcomes.
- **Validation:** End-to-end lead-to-opportunity workflows, import/merge fixtures, role-scope checks, field configuration usability, and representative workflows from discovery segments.

### AI-001/002/003/004 — Evidence-linked intelligence and governed autonomy (P0)

- **Rationale:** Uncited or inferred AI output can become false customer facts or unfair employee judgments. Initial AI should deliver trustable assistance before broad autonomy.
- **Actors/story:** Employee, manager, admin. As a user, I inspect evidence and uncertainty, correct errors, and decide which suggested action to accept.
- **Functional requirements:** Transcribe eligible audio; produce concise summary; link factual claims to transcript spans/timestamps where available; distinguish explicit statement, extracted fact, inference, and recommendation; confidence/uncertainty at field/claim level when meaningful; show missing evidence and language/audio limitations; allow authorized corrections to transcript/insight/CRM suggestion with prior value, actor, timestamp, and source provenance; support employee review/correction of attributed insights; organization-level action permissions remain configurable as a long-term control, but launch defaults are simple and assistive: read-only analysis and drafts/suggestions; no external messages or consequential changes without explicit approval. Enable higher autonomy only by explicit, permissioned organization setting and audit, once capability is validated.
- **Business rules:** AI inference is not a verified fact. If evidence is absent or confidence below the organization’s validated threshold, withhold or label uncertain and do not include in verified metrics. Corrections do not rewrite original audio/transcript provenance. Employee coaching/score decisions cannot rely solely on model output. No AI commits external action at launch.
- **Acceptance:** Given a summary contains a factual claim and transcript evidence exists, when opened, then user can navigate to the supporting span. Given a claim is an inference, then it is labeled as inference, not explicit customer statement. Given confidence/evidence is insufficient, when extraction is generated, then the field remains unverified and is routed for review or omitted. Given a user corrects a claim, then original value, corrected value, actor, time, and source remain inspectable. Given an AI task suggestion is generated, then no task is created until user accepts or an explicitly enabled policy permits it.
- **Dependencies:** Recording lifecycle, transcription quality, evidence representation, permission system, review UI, AI evaluation and usage safeguards.
- **Permissions/security:** Separate transcript/audio, AI insight, correction, approval, and policy administration; AI processing is tenant-scoped and retention-aware; no training reuse assumption is made.
- **Failure handling:** Model/timeouts/language mismatch/poor audio show status and do not produce fabricated success; retry is idempotent; corrections remain available when generation fails; disable affected AI feature when quality regression is detected.
- **Impact:** Data concepts for claim, evidence span, confidence, classification, version, correction, and review state. APIs need versioned suggestion/accept/reject/correction outcomes. UI emphasizes evidence and employee correction. Evaluation needs representative multilingual/noisy audio and human rubric. No specific model/provider is selected.
- **Validation:** Blind human review against transcript/source; evidence coverage, false assertion and correction rates; low-confidence challenge cases; permission, deletion, audit, and regression tests; evaluate by language/device/source cohort.

### CRM-004, WF-001/002 — Follow-up and observable automation (P0/P1)

- **Rationale:** Commitments need an owner and due-date discipline. Automated sequences can annoy customers or continue after a response/opt-out unless stop conditions and execution history are explicit.
- **Actors/story:** Employee, manager, workflow admin. As an employee/admin, I want the next step captured and any approved sequence to stop when the customer responds, converts, or opts out.
- **Functional requirements:** P0 manual task creation and user-accepted AI task suggestions with customer, owner, source, status, and due date only if known/entered. P1 configurable sequences can create internal reminders and, only if separately approved, external messages through a permitted channel. Each run records trigger, policy/config version, evaluated conditions, planned action, approval, attempt, idempotency key, result, retry, and actor/system. Stop/cancel when response is detected through supported integration, conversion/closure, opt-out, sequence cancellation, or authorization loss. Overdue escalation is configurable and scoped.
- **Business rules:** Never invent deadlines. Stop conditions take precedence over pending scheduled actions. No automatic message without authorized channel/template, opt-in/valid basis, and policy approval. Retries cannot duplicate external side effects; unclear delivery is marked unknown pending reconciliation.
- **Acceptance:** Given an AI suggestion lacks a due date, when accepted, then the task has no invented date and prompts the user as appropriate. Given an active sequence receives a response or opt-out, when next action is evaluated, then future sends stop and the reason is recorded. Given a delivery timeout has unknown outcome, when retry is considered, then idempotency/reconciliation prevents an untracked duplicate.
- **Dependencies:** CRM, task/notification system, integration delivery receipts, consent state, approval policy, execution log.
- **Permissions/security:** Workflow authoring, approval, external-channel send, and execution-log access are distinct and scoped.
- **Failure handling:** Paused/failed/cancelled/unknown states visible; retries are bounded/configurable (exact policy in TDD); disabled credentials stop sequence and notify admin; manual follow-up remains available.
- **Impact:** Schema/API concepts for sequence, version, enrollment, stop reason, run log, idempotency, delivery status, approval. UI needs sequence editor/status and clear execution detail; operations need queue/retry visibility.
- **Validation:** Duplicate-event, late-response, opt-out race, conversion race, provider timeout, permission revoke, approval expiry, and retry tests; review usability with admins and employees.

### AN-001/002/003 — CRM and operational analytics (P0/P1)

- **Rationale:** Decisions require consistent metrics; absent data cannot be treated as zero, and recording coverage cannot stand in for employee performance.
- **Actors/story:** Manager, owner, analyst. As a manager, I view scoped pipeline and operational outcomes with definitions, freshness, and coverage limitations.
- **Functional requirements:** P0 role-scoped dashboard for CRM pipeline, ownership/next-step coverage, tasks/overdue, call/recording processing, and follow-up. P1 adds revenue by team/source, funnel conversion, response time, cycle length, aging, lost reasons, productivity, and forecast as an estimate with assumptions. Each chart/table carries period, timezone, scope, definition, denominator, source coverage, freshness, and status. Authorized filters/export are logged. Show recording/source cohort when interpreting call measures.
- **Business rules:** Explicitly distinguish zero, unavailable, incomplete, stale, estimated, and measured. Excluded records/coverage gaps are disclosed. Forecasts are not commitments. Do not rank employee performance on recording availability or call count alone.
- **Acceptance:** Given a metric’s source feed is incomplete, when shown, then its incomplete state/coverage is visible and it is not rendered as a true zero. Given two teams have different recording coverage, when compared, then coverage is disclosed and the view does not imply equivalent evidence. Given user requests out-of-scope export, then access is denied and audit recorded.
- **Dependencies:** CRM event history, hierarchy, data definitions, reliable source coverage, analytics permissions.
- **Permissions/security:** Row/entity scope applies to aggregates and exports; prevent inference of out-of-scope data through small cohorts as defined in privacy review.
- **Failure handling:** Stale/partial data is labeled; unavailable source does not silently disappear; export failure gives actionable status.
- **Impact:** Stable metric definitions and data lineage; API/query contracts carry coverage/freshness; UI includes definitions and incomplete-state patterns; data operations monitor refresh lag.
- **Validation:** Reconcile sample dashboard values with source records; role-scope and partial-feed tests; pilot review of definitions and interpretation with users.

### COACH-001/002 — Fair coaching and employee review (P1)

- **Rationale:** Conversation reviews can affect employee reputation and opportunity. Missing/poor recordings and AI judgments must not create unfair conclusions.
- **Actors/story:** Manager and employee. As an employee, I can see relevant coaching evidence and challenge factual errors; as a manager, I assess only observable criteria.
- **Functional requirements:** Configurable scorecard criteria with behavior descriptions; every evidence-based rating links to recording/transcript span; manager judgment is labeled separately. Each criterion supports “not observed,” “insufficient evidence,” and “not applicable,” not forced scoring. Employees can view eligible feedback, acknowledge without implying agreement, submit correction/appeal/context, and see resolution status. Manager can amend with reason; original and resolution history remain auditable. AI may suggest coaching themes but cannot independently determine performance or discipline.
- **Business rules:** Missing recording, inaccessible audio, language mismatch, or insufficient evidence is not a negative score. No aggregate score is calculated as if excluded criteria were failures. Recording coverage and evaluator are disclosed. Local employment/privacy review governs access/retention.
- **Acceptance:** Given audio is unavailable or criterion is not observable, when scorecard is completed, then evaluator may mark insufficient evidence and no failure score is imputed. Given an employee disputes a transcript-derived fact, when appeal is submitted, then the item is marked under review and an authorized reviewer records an outcome and reason. Given employee acknowledges feedback, then acknowledgment is not represented as agreement.
- **Dependencies:** Permissioned recording review, scorecard configuration, employee identity, audit, notification.
- **Permissions/security:** Employee sees only feedback governed by organization policy; manager access respects hierarchy; appeal discussion is scoped; exports restricted.
- **Failure handling:** Missing evidence blocks evidence-based rating; review assignment/notification failure remains visible; unresolved appeal cannot be silently marked resolved.
- **Impact:** Scorecard criterion evidence and review case concepts; APIs/UI support status/response and immutable history; analytics excludes insufficient evidence appropriately.
- **Validation:** Scenario-based fairness review across device/language/source cohorts; employee/manager usability research; audit sampling of disputed cases and score calculations.

### INT-001/002/003 — Integration, cloud telephony, WhatsApp (P1; conditional)

- **Rationale:** External systems increase reliability, privacy, and policy burdens. They should be scoped and observable, and only built where discovery/pilot need is confirmed.
- **Actors/story:** Admin, integration actor, employee. As an admin, I authorize a named connector, inspect its health and control its data scope.
- **Functional requirements:** P1 capability framework for scoped API credentials, webhooks, idempotency keys, event logs, retries, revocation, import/export, and delivery status. Cloud telephony connector is chosen only for a validated pilot need; provider events/recordings enter the common lifecycle. WhatsApp Business is not assumed approved for P0; if approved, support only permitted business messaging/templates, opt-in/opt-out, delivery/response where provider supports, communication history, and stop conditions. Calendar/HR/accounting/ERP are future candidates only.
- **Business rules:** No credentials or provider choice inferred from the prompt. Opt-out and revoked authorization halt communications. Provider delivery status is not equivalent to customer receipt/read unless explicitly reported. Webhooks must not create duplicate side effects.
- **Acceptance:** Given a connector credential is revoked, when sync runs, then it pauses and admin sees the reason. Given the same event is delivered repeatedly, then one logical record/action is created and duplicates are visible in logs. Given WhatsApp approval/consent is absent, then no message is sent. Given provider is not chosen for the pilot, then core workflow remains available through manual import.
- **Dependencies:** Owner/provider approval, legal/privacy review, connector documentation, secure credential handling, integration operations.
- **Permissions/security:** Scopes per tenant/action, secret rotation/revocation, event signature validation, least-privilege system actor, audit and data minimization.
- **Failure handling:** Invalid payload, rate limit, outage, delayed event, unknown delivery, and mapping error have separate states; retries bounded and idempotent; dead-letter/reconciliation process defined in TDD.
- **Impact:** Integration registry, scoped credential/event and execution records; API/webhook contracts documented; admin connection health and log view; security threat modeling. No provider or framework locked.
- **Validation:** Contract tests against selected sandbox, replay/duplicate/out-of-order tests, credential revoke, outage recovery, consent/opt-out race tests, and operational runbook exercise.

### CFG-001 — Self-service industry configuration (P1)

- **Rationale:** Universal use requires adaptation without bespoke forks, but excessive setup burdens small teams and templates must be validated.
- **Actors/story:** Owner/admin. As an admin, I configure terminology and fields for my workflow using safe defaults and can preview changes.
- **Functional requirements:** Templates may seed fields, pipeline stages, qualification questions, scorecards, and reports. Admin can customize labels, fields, requiredness, stages, and workflow conditions within supported primitives. Template adoption is optional; changes are previewed and existing data migration effects disclosed. Configuration versions and effective dates are tracked.
- **Business rules:** Templates are recommendations, not claims of industry completeness. Removing fields/stages cannot silently destroy historic values. Configuration cannot bypass access, consent, or audit rules.
- **Acceptance:** Given an admin applies a template, when previewed, then affected fields/stages and migration implications are shown before activation. Given a field is retired, then historical values remain accessible according to permissions and retention.
- **Dependencies:** Discovery, CRM configuration model, migration/versioning, permission system.
- **Permissions/security:** Configuration changes restricted and audited; field-level sensitivity supported where needed.
- **Failure handling:** Invalid configuration is rejected atomically; migration failure leaves prior version active and reports affected records.
- **Impact:** Versioned configuration and migration records; admin APIs/UI; tests for old records and reports across config revisions.
- **Validation:** Pilot setup task completion, configuration error rate, time-to-first-value, and segment-specific usability interviews.

### OPS-001/002/003 — Reliability, monitoring, usage controls (P0/P1)

- **Rationale:** Media and AI work is asynchronous and costly to operate; invisible queues and unbounded retries undermine trust and service health.
- **Actors/story:** Operations, organization admin, employee. As an operator/admin, I can identify backlog/failure and limit unsafe workload with an explanation.
- **Functional requirements:** P0 queue/job lifecycle for import, upload, transcription, analysis, deletion, and integration events; timestamps, retry count, terminal outcome, tenant attribution, alertable error class, capacity safeguard and user-visible delay/rejection. P1 authorized usage dashboard for recording duration/size, processing volume, AI usage and estimated service cost; configurable thresholds/alerts; no customer billing/plan enforcement. P1 backup/restore and disaster recovery objectives are set in TDD and verified by exercise before production commitment.
- **Business rules:** Operational measures minimize content exposure. Safeguards are communicated, do not silently drop accepted work, and are applied consistently. AI cost estimate methodology is disclosed as estimate.
- **Acceptance:** Given accepted work is queued, then it reaches success, actionable failure, policy cancellation, or explicitly pending state; it never disappears. Given threshold is reached, then the user/operator sees the limiting state and next action. Given restore exercise is run, then measured recovery evidence is compared with approved RTO/RPO (values remain open until capacity/risk review).
- **Dependencies:** Queue/process observability, usage accounting, alert ownership, backup infrastructure and TDD.
- **Permissions/security:** Tenant usage visible only to authorized tenant roles; platform costs restricted to operators; logs avoid transcript/audio content and secrets.
- **Failure handling:** Retry exhaustion routes to actionable support/replay; alerts distinguish service/provider/AI/storage failures; restore failures trigger incident process.
- **Impact:** Job, attempt, usage, alert, backup and recovery records; admin/operator dashboards; APIs/status events; monitoring and runbooks. Specific technology remains open.
- **Validation:** Fault injection, load/backlog, retry/idempotency, alert delivery, quota explanation, backup restoration and disaster recovery drill.

### GOV-001/002/003 — Privacy, security, audit, lifecycle (P0)

- **Rationale:** CRM, recordings, employee activity, transcripts, and AI derivatives are sensitive and must follow purpose and organization policy end-to-end.
- **Actors/story:** Admin/privacy role, employee, tenant user, platform operator. As an authorized privacy admin, I govern access, retention, export, and deletion with completion evidence.
- **Functional requirements:** Tenant isolation across records, files, search, AI, analytics, exports, integrations, notifications, and background jobs; strong authentication/session controls in detailed design; purpose-limited recording authorization and revocation; notices and consent/disclosure records as required by reviewed policy; configurable retention and hold; export and deletion request workflows covering source recording, transcript, summary, extracted fields, embeddings/derivatives if any, caches and backups under stated lifecycle; audit material access, policy, export, correction, AI action, role/admin changes, deletion and exceptional support access.
- **Business rules:** No legal compliance claim is made by the product spec. Applicable jurisdictions/use cases require qualified review. Deletion status distinguishes queued, in progress, completed, held, failed, and backup-expiry pending; completion scope is explicit. Revocation stops future collection/access; existing data follows retention/deletion policy.
- **Acceptance:** Given a deletion request, when eligible, then all listed derived artifacts receive tracked deletion outcomes and requester sees completion or specific hold/pending status. Given a background process receives tenant data, then tenant scope is verified and cannot be changed by untrusted input. Given support access expires, then tenant content is unavailable to that actor.
- **Dependencies:** Legal/privacy review, data inventory, retention schedule, backup policy, permission and audit design.
- **Permissions/security:** Separate audio/playback, transcript, export, deletion, policy administration and audit read. No routine Super Admin content access. Sensitive actions attributable and tamper-resistant per TDD.
- **Failure handling:** Partial deletion is never reported complete; retries and backup expiry are visible; authorization revocation failure alerts; cross-tenant denial does not disclose existence.
- **Impact:** Data lineage/deletion state and audit events; scoped APIs; user/admin lifecycle UI; security/privacy threat assessment and data-flow map. Signed URL behavior and encryption specifics belong in TDD.
- **Validation:** Cross-tenant negative tests, access matrix, data export/deletion sampling, revocation tests, audit completeness, privacy review, backup deletion semantics review.

### UX-001/002 — Unified daily workspace and later handoff (P0/P2)

- **Rationale:** Employees need one coherent place to act; complex dashboards and disconnected call lists reduce adoption. Human-to-AI handoff may later help service workflows but is not established as launch need.
- **Actors/story:** Employee, manager, owner. As an employee, I see assigned customers, due/overdue work, recent calls, recording health, and approvals in one daily workspace.
- **Functional requirements:** P0 Android-first daily view for owned/assigned queue, tasks, customer context, call/recording status, next actions, quick note/task updates, sync state, and clear empty/error states. P0 web dashboard supports management/configuration and scoped team views. P2 assess human-to-AI handoff: AI handles bounded first response or internal triage only if future discovery, explicit notice/consent, scope, escalation, transcript continuity, human takeover, and audit are approved.
- **Business rules:** Work list honors scope and priority rules; no user is penalized for unavailable recordings. Human handoff never loses context or implies the AI is human.
- **Acceptance:** Given an employee opens the daily view with due tasks and an unprocessed recording, then both appear with clear actions and current status. Given offline sync, then local work and pending state are clear and do not appear server-confirmed. For future handoff, given a request exceeds AI scope or user asks for a person, then it routes to a human with context and explicit status.
- **Dependencies:** CRM/task and recording lifecycle, notifications, offline/sync behavior, usability discovery.
- **Permissions/security:** The view shows only permitted records; sensitive audio is not previewed solely because a task is assigned.
- **Failure handling:** Stale data marked, failed sync actionable, assignment gaps visible; future handoff failure routes to safe human/manual channel.
- **Impact:** Unified activity feed/work queue and consistent status vocabulary; navigation and notification design; future handoff requires conversation/session and routing concepts, not P0 implementation.
- **Validation:** Employee task-based usability tests on representative Android devices; measure task completion and missed-state comprehension; handoff prototype research before any P2 commitment.

### DISC-001 — Discovery and pilot segment validation (P0)

- **Rationale:** Universal market positioning is not proof of broad fit; an explicit discovery gate prevents product assumptions from being presented as validated facts.
- **Actors/story:** Product owner, researcher, pilot customer. As a product team, we validate a defined segment and workflows before making market-fit claims.
- **Functional requirements:** Execute discovery plan in Section 2, select a primary pilot cohort, document recruitment/sampling, consent, workflow maps, device/source mix, unmet needs, segment-specific configuration, excluded cases, and hypotheses. Pilot reports distinguish usability, descriptive outcomes, and causal claims.
- **Business rules:** No universal-fit claim from one segment or convenience sample. No source facts are fabricated; unknowns stay open.
- **Acceptance:** Given pilot entry is proposed, when evidence pack is reviewed, then it includes segment rationale, user roles, representative workflows/device mix, privacy approval, success definitions, and known limitations. Given findings conflict across segments, then requirements are recorded as common primitive vs segment configuration vs deferred need.
- **Dependencies:** Access to candidate organizations, research consent/privacy, prototype/product readiness, owner decision.
- **Permissions/security:** Research data minimized, consented, access-controlled, and separated from production customer data where appropriate.
- **Failure handling:** Recruitment gaps or unrepresentative device coverage are disclosed and pilot claims narrowed; no unsupported generalization.
- **Impact:** Research artifacts and product decision log; no mandated runtime schema/API changes. UI/config changes flow through normal requirements governance.
- **Validation:** Review protocol, sample coverage, anonymized findings, design-partner confirmation, and explicit pilot go/hold decision.

### NFR-001 — Non-functional quality system (P0)

- **Rationale:** Vague quality goals cannot guide pilot readiness. Targets must be measurable and ratified against actual pilot scale.
- **Actors/story:** Product, engineering, operations, security, users. As a stakeholder, I need observable quality targets and declared measurement boundaries.
- **Functional requirement:** Maintain supported device matrix; accessibility/localization readiness; performance and availability objectives; recoverable asynchronous work; data integrity/provenance; tenant security; portability; monitoring with content minimization. Proposed pilot thresholds appear in Section 8 and are not confirmed commitments.
- **Business rules:** Do not claim target achieved without defined cohort, denominator, source, window, and exclusions. Targets requiring capacity or architecture are ratified in TDD before pilot.
- **Acceptance:** Given a pilot threshold is reported, then its measurement boundary, cohort, sample, exclusions, and observed result are included. Given a security/privacy issue blocks launch, then pilot entry is held until approved disposition.
- **Dependencies:** TDD, capacity plan, security/privacy review, supported-device matrix, instrumentation.
- **Permissions/security:** Quality evidence is accessible to responsible reviewers; production data is minimized in diagnostics.
- **Failure handling:** Target miss creates tracked remediation/accepted limitation and go/hold decision; missing telemetry is not treated as a pass.
- **Impact:** Instrumentation and test evidence, not a fixed technology choice. API/UI contracts expose status/freshness and error states.
- **Validation:** Section 8 targets and Section 9 pilot gate; review at each release and after material change.

## 6. User journeys and shared business rules

### Core journeys

1. **Organization setup:** Owner creates/joins verified tenant → configures structure, roles, defaults, retention and AI review settings → imports/invites employees → employees complete Android capability check.
2. **Call to customer action:** Employee places normal SIM call or uses an approved provider → metadata/recording enters only if available and authorized → match is suggested or reviewed → transcript/summary links evidence → employee corrects/accepts → task is created and owned.
3. **Manual recording recovery:** Employee selects one or more existing files → validates consent/purpose and format → upload status/resume/retry → duplicate/match checks → process or explain failure → delete/retain by policy.
4. **Manager review:** Manager opens scoped team view → sees source coverage and incomplete data → reviews evidence → coaches against observable criteria → employee can respond or appeal.
5. **Automation:** Approved trigger enrolls eligible customer → action waits for configured approval as required → response/conversion/opt-out stops pending work → run log reports outcome and retries safely.

### Shared business rules

- Tenant membership is explicit; no self-registration grants access to an existing organization.
- A user/system actor may access only explicitly granted records and actions within scope.
- Recording access is purpose-limited, authorized, revocable, and subject to device/provider availability.
- MatriX never promises universal SIM call recording or fabricates unavailable metadata.
- Manual import is a usable baseline; telephony integration is optional until selected and validated.
- Uncertain recording matches and AI claims remain unverified until reviewed as policy requires.
- Explicitly stated facts and AI inferences are visually and structurally distinct.
- No external communication occurs without approved channel, consent/policy, and authorization.
- Retries are idempotent; uncertain delivery is never falsely represented as success.
- Missing data is not zero; inaccessible recording is not employee failure.
- Retention, deletion, holds, derived data, and backups have visible lifecycle status.
- Material access, correction, configuration, export, AI action, and deletion are auditable.

## 7. Product-level impact summary

| Area | Required impact |
|---|---|
| Data/schema | Tenant-safe CRM entities/relationships; configurable fields and pipeline versions; provenance/history; recording source and authorization; upload/job lifecycle; evidence spans/confidence/corrections; coaching appeal; workflow run/idempotency; integration logs; usage and deletion lineage. Exact schema is TDD. |
| APIs/events | Scoped CRUD/import/export; resumable upload/status; processing lifecycle; review/correction/approval; idempotent workflow and provider events; usage/deletion status. Contract versioning, auth, and provider-specific details are TDD. |
| Frontend | Confirmed Next.js + TypeScript; Android-first employee app and web-first management dashboard. Other frontend libraries are not confirmed. Build customer daily workspace, configurable CRM, evidence review, recording diagnostics, admin governance, and scoped analytics. |
| AI | Provider/model unselected. Evidence-linked factual claims, explicit/inference classification, confidence, human correction, language/audio quality evaluation, organization policy, and cost/usage visibility. Begin with assistive autonomy. |
| Security/privacy | Tenant isolation across all surfaces and background processing; separate audio/transcript/export/policy permissions; authorization/revocation, audit, retention, deletion, exceptional support access, threat model and legal review. |
| Operations | Queue visibility, bounded/recoverable retries, integration/AI monitoring, failure alerts, capacity safeguards, backup/restore and disaster recovery objectives. Values/technology in TDD. |
| Integrations | Start with manual CSV/file workflows. Add connector only after owner/provider approval, validated use case, scoped permissions, policy/legal review, and failure/runbook readiness. |

## 8. Non-functional requirements and proposed pilot targets

Values below are **recommendations for pilot ratification**, not confirmed service commitments. Set target workload and measurement boundaries before testing. Reconcile any later service objective against these definitions in the change log.

| ID | Requirement and proposed target | Measurement boundary |
|---|---|---|
| NFR-AVAIL | Consider 99.5% monthly availability for core CRM/web during pilot service window. | Exclusions and incident measurement approved before pilot; external AI/provider time separated. |
| NFR-PERF | p95 under 3 seconds for agreed common web/mobile interactive reads at declared pilot load. | Excludes large exports and external AI processing; device/network cohort recorded. |
| NFR-UPLOAD | At least 99% of eligible upload attempts reach success or actionable terminal failure; interrupted upload resumes or gives a recovery action. | Exclude user cancellations and disclose denominator/exclusions. |
| NFR-PROC | 100% of accepted recordings show a current state and eventual success, actionable failure, policy cancellation, or explicit pending status. | No silent disappearance; duration measured by source/cohort. |
| NFR-ISOLATION | 100% pass on agreed cross-tenant access suite before pilot and after material access-control changes. | Records, media, search, AI, analytics, exports, notifications, integrations, background jobs. |
| NFR-AUDIT | 100% of defined sensitive actions create attributable audit evidence or a visible failure to complete. | Sensitive action catalogue approved before pilot. |
| NFR-DELETE | 100% of sampled eligible requests reach visible terminal state within configured policy window. | Derived content and backup lifecycle included; holds reported separately. |
| NFR-EVIDENCE | 100% of factual generated summary claims link evidence when evidence exists; unsupported claims are withheld or marked uncertain. | Human-reviewed sample/rubric agreed before pilot; not a general accuracy guarantee. |
| NFR-ACCESS | Supported Android matrix maintained; accessibility checks cover screen readers, scalable text, contrast, focus, and non-color status. | Device/version list and test method published for pilot. |
| NFR-RECOVERY | Backup/restore objectives (RTO/RPO) set by risk/capacity review and demonstrated before production commitment. | Exact values open; record exercise date, data scope, and measured recovery. |

## 9. Validation, success measures, and pilot gate

### Validation approach

- Validate each P0 journey end-to-end and each requirement through its listed method.
- Test device/source cohorts separately; report recording availability only for defined eligible calls and authorized sources.
- Evaluate AI with human-reviewed samples spanning target languages, accents, noise, overlapping speakers, industry vocabulary, and low-confidence conditions. Agree sampling/rubric before claims.
- Reconcile analytics against source records; distinguish measured, estimated, incomplete, stale, and unavailable.
- Exercise tenant isolation, permissions, revocation, deletion, idempotency, retries, backup recovery, and incident alerts.
- Use usability sessions with employees, managers, and admins from the selected pilot segment; include low-connectivity and unsupported recording cases.

### Pilot measures

Capture baseline before interpreting change. Measures include organization/user activation; time to first record/task; weekly employee use; records with owner and next step; overdue task rate; duplicate/merge rate; accessible recording rate by device/provider/source; upload terminal-state and recovery rates; match correction rate; transcription completion/latency; evidence coverage and AI correction/acceptance/rejection; coaching appeal/resolution; integration lag; deletion completion; usage/cost estimates; and support incidents. Report denominators, coverage, missingness, cohort, time window, and privacy limits. Descriptive before/after movement is not causal proof.

### Pilot entry and exit

**Entry:** chosen segment and participant roles documented; research/privacy approvals and customer notices reviewed; supported device/source scope declared; core journeys configured; data retention/deletion and support process tested; thresholds ratified; open dependencies assigned.

**Exit/proceed decision:** P0 journeys work for cohort; device matrix and unsupported fallback are clear; tenant/role controls pass; accepted uploads/jobs have terminal/recoverable state; AI output meets the agreed evidence review rubric and corrections work; no unapproved external action occurs; operational and adoption baselines are complete; defects/limitations and segment representativeness are documented; product, operations, security/privacy, and pilot owners explicitly record proceed/hold.

## 10. Roadmap, dependencies, risks, open decisions, traceability

### Roadmap

| Stage | Scope |
|---|---|
| P0 | Organization/access foundation; Android capability setup; manual recording import/recovery; complete core CRM; assistive evidence-linked AI; tasks; basic scoped analytics; tenant/privacy lifecycle; operational observability; daily employee workspace. Cloud telephony is optional unless approved for pilot. |
| P1 | Workflow sequences and execution observability; coaching fairness/appeals; expanded analytics; self-service templates; recording health centre enhancements; API/webhook framework; selected integrations; AI usage transparency. WhatsApp conditional on approval. |
| P2 | Broad integrations/providers, advanced forecasting/AI autonomy, international markets, human-to-AI handoff, advanced configuration, and commercial packaging after separate decisions. |

### Key risks and responses

| Risk | Response |
|---|---|
| Android/OEM availability varies | Capability matrix, authorized sync only, manual import and source-specific reporting. |
| Segment variation makes “universal” scope too broad | Discovery gate, common primitives, configurable templates, staged segment validation. |
| AI fabricates or overstates claims | Evidence links, fact/inference labels, confidence, human correction, assistive defaults. |
| Coaching penalizes missing evidence | Insufficient-evidence state, employee appeal, no AI-only performance decision. |
| Automation sends after response/opt-out | Stop conditions, idempotency, approval, execution history and race-condition tests. |
| Provider outage/duplicate event | Optional provider selection, recoverable state, idempotency, operational runbooks. |
| Sensitive audio or derived data exposure | Granular permissions, tenant isolation, access audit, retention/deletion lineage and qualified review. |
| Metrics incentivize volume | Show coverage and definitions; never equate recording/call count with quality. |
| Configuration overwhelms small teams | Sensible defaults and preview; templates optional and evidence-based. |
| Cost/service load grows unexpectedly | P0 safeguards and monitoring; P1 usage transparency; no billing inference. |

### Dependencies

Android compatibility/device validation; selected pilot segment and design partners; privacy/legal review for target use; transcription/AI evaluation capability and provider selection in TDD; data and permission model; storage/queue/backup operations; provider selection only if pilot needs it; product design for CRM configuration and daily workflow; owner ratification of pilot thresholds.

### Open owner decisions

1. Which initial segment and comparison segment should the discovery plan recruit?
2. Which pilot cohort, devices, call sources, and supported Android versions are in scope?
3. Is a cloud telephony connector necessary for the first pilot? If yes, which provider and what event/recording scope?
4. Which audio formats, file size/duration limits, and upload behavior should be promised after device/storage validation?
5. Which initial pipeline defaults and required opportunity fields are appropriate for the chosen segment?
6. What are the organization’s approved recording notice/consent responsibilities, retention defaults, holds, and deletion windows after legal review?
7. Which AI fields and languages are in P0, and what human rubric/threshold defines usable evidence and confidence?
8. Which role may access audio, transcripts, coaching feedback, exports, deletion, and AI policy settings by default?
9. Which P0 numerical targets and pilot workload should be ratified? What RTO/RPO is required before broader production?
10. Is WhatsApp Business desired after policy/provider approval, or should it remain a later discovery item?
11. Which other stack choices, AI provider, cloud, data store, authentication, and integration standards are approved in a separate TDD?

### Traceability and governance

The Section 4 register is authoritative. Each listed requirement has one complete specification in Section 5 or is explicitly bounded in Section 4 and shared rules. Stories US-01 through US-14 correspond respectively to organization/access, recording health, CRM, AI, follow-up, analytics, coaching, integrations, configuration, operations, governance, workspace, market discovery, and NFR validation. IDs in retired v1.0 tables are not active requirements unless mapped into this register; no orphan traceability entries are valid. New requirement proposals must include ID, priority, rationale, actor/story, functional behavior, business rules, Given/When/Then, dependencies, permissions/security, failure handling, product-level impact, and validation method before acceptance.

### Change log

| Version | Date | Change |
|---|---|---|
| 1.0 | 8 Dec 2026 | Consolidated baseline. |
| 1.1 | 8 Dec 2026 | Reorganized around a single authoritative register; completed core account/company/opportunity CRM scope; made manual import the guaranteed recording baseline and provider integrations conditional; introduced discovery/pilot segment gate, evidence classification and employee appeal, fair coaching rules, assistive AI defaults, workflow execution observability and stop conditions, daily workspace, AI usage visibility, integration governance, deletion lineage, recovery and backup requirements, reconciled measurable pilot targets, and explicit owner decisions. Preserved confirmed MatriX identity and decisions; excluded unapproved product positioning and technology choices. |
