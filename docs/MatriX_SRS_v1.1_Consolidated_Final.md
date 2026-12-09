# MatriX — Software Requirements Specification (SRS)

**Document ID:** MAT-SRS-001  
**Version:** 1.2 — Technology-Aligned Consolidated Baseline  
**Date:** 9 December 2026  
**Status:** Consolidated requirements baseline with confirmed technology stack for technical design (TDD) and implementation planning  
**Product:** MatriX — Universal CRM and AI Call Intelligence Platform

---

## Document Control

| Field | Value |
|---|---|
| Document title | MatriX Software Requirements Specification |
| Document ID | MAT-SRS-001 |
| Version | 1.2 |
| Status | Consolidated baseline (technology-aligned) |
| Product owner | MatriX product team |
| Primary audience | Product, engineering, QA, security, operations, pilot customers |
| Confirmed technology stack | Web: Next.js + TypeScript, Tailwind CSS, shadcn/ui, Geist, GSAP, Lenis, Framer Motion (Motion), Recharts (Vercel); Backend: Python + FastAPI + Custom FastAPI auth (Render); Data/Storage: Supabase PostgreSQL + SQLAlchemy + Alembic, Supabase Storage private buckets; AI/STT: Google Gemini + Gemini audio capabilities; Email: Brevo; Planned commercial billing: Razorpay; Android intake: Manual user-selected import |
| Open technology decisions | Exact Gemini model/API; Native Android framework (Kotlin candidate); Background processing (Redis + Celery or alternative); real-time updates, search, observability, push/in-app notifications (see Section 20 and Section 24) |

### Revision history

| Version | Date | Description |
|---|---|---|
| 1.0 | 8 December 2026 | Initial MatriX requirements baseline |
| 1.1 | 8 December 2026 | Consolidated improvements covering CRM foundations, Android recording workflows, AI governance, tenant isolation, reliability, testing, and operational readiness |
| 1.2 | 9 December 2026 | Integrated confirmed technology stack (Next.js/Tailwind/shadcn/ui/Recharts on Vercel, Python/FastAPI + custom auth on Render, Supabase PostgreSQL/SQLAlchemy/Alembic, Supabase Storage private buckets, Google Gemini + audio STT via provider-independent adapter, Brevo email, Razorpay for planned commercial billing), updated affected technical requirements, and added the Technology and Architectural Decision Register |

### Requirement conventions

- **MUST**: mandatory for the stated release or capability.
- **SHOULD**: expected unless a documented and approved reason exists.
- **MAY**: optional capability.
- **P0**: required for the initial pilot/release.
- **P1**: important follow-on capability.
- **P2**: later enhancement.
- Each requirement has a stable identifier to support design, implementation, testing, and change traceability.
- Requirements are technology-neutral unless a technology decision is explicitly marked as confirmed.

---

# 1. Introduction

## 1.1 Purpose

This Software Requirements Specification defines the functional and non-functional requirements for MatriX, a multi-tenant, multi-industry Customer Relationship Management (CRM) platform with AI-powered call intelligence.

It establishes a common requirements baseline for product discovery, architecture, implementation, verification, security review, and pilot readiness. It is intended to reduce ambiguity between product expectations and engineering implementation.

## 1.2 Product vision

MatriX aims to provide organizations with a configurable CRM foundation that can support different industries without creating a separate application for every industry. Its primary differentiator is the combination of complete CRM workflows with AI-assisted analysis of customer conversations and calls.

The platform will provide:
- A shared CRM foundation for customers, leads, accounts, opportunities, activities, and tasks.
- Configurable terminology, fields, pipelines, workflows, and organization structures.
- An employee-facing Android experience.
- A web-based management and administration experience.
- Call recording intake and lifecycle management.
- AI-assisted transcription, summaries, extraction, evaluation, and recommendations.
- Reporting and operational visibility for managers and administrators.
- Strong tenant isolation and organization-scoped access control.

## 1.3 Scope

This SRS covers the product capabilities, system boundaries, user roles, functional requirements, quality attributes, security expectations, data requirements, integration boundaries, and release criteria.

It does not constitute a detailed technical design. Detailed implementation decisions are to be documented in a Technical Design Document (TDD) after the open architecture decisions in this SRS are resolved.

## 1.4 Intended audience

- Product owner and product managers
- UX/UI designers
- Frontend and Android engineers
- Backend and platform engineers
- AI/ML engineers
- QA and automation engineers
- Security and privacy reviewers
- DevOps/SRE and support teams
- Pilot organizations and designated stakeholders

## 1.5 Product principles

1. **Universal foundation, configurable experience:** common CRM concepts should be reusable while industry-specific differences are configurable.
2. **Tenant isolation by design:** every tenant-owned record and operation must be scoped to the correct organization.
3. **AI as an assistant:** AI output must be reviewable, correctable, and traceable; it must not silently replace human judgment in consequential workflows.
4. **Evidence over unsupported confidence:** AI-generated claims should link to source call evidence where possible and communicate uncertainty.
5. **Mobile employee experience:** employees should be able to complete core assigned work from Android.
6. **Web management experience:** managers and administrators should have a comprehensive web workspace.
7. **Resilient ingestion:** recording upload and processing must tolerate intermittent connectivity, retries, and partial failures.
8. **Operational transparency:** failures, processing states, costs, and quality must be observable.
9. **Privacy and lawful use:** recording, transcription, retention, and AI processing must be designed around applicable legal and contractual obligations.
10. **Incremental extensibility:** the initial release should avoid premature microservice complexity while preserving clear module boundaries.

---

# 2. Product Overview

## 2.1 Product description

MatriX is a multi-tenant CRM and AI call intelligence platform. Organizations use it to manage customer relationships and work pipelines, capture or import authorized call recordings, derive structured insights from conversations, and use those insights to improve follow-up and operational decisions.

## 2.2 Target customers

The product is intended for organizations in multiple industries where customer interactions, leads, sales pipelines, service conversations, or employee-customer calls are important.

The initial pilot must validate the shared platform against a small number of representative industries. MatriX MUST NOT claim that every industry workflow is supported merely because the data model is configurable.

## 2.3 Product surfaces

| Surface | Primary users | Purpose | Priority |
|---|---|---|---|
| Web application | Owners, admins, managers, supervisors | Organization setup, CRM management, analytics, configuration, review | P0 |
| Android application | Employees and field/sales/service staff | Assigned work, customer records, call-related workflows, recording upload | P0 |
| Super Admin workspace | Restricted MatriX internal operators | Platform-level support and tenant operations | P0, restricted |
| Background processing | System services | Recording processing, AI tasks, notifications, retries | P0 |

## 2.4 System boundary

MatriX is responsible for its application workflows, authorization, CRM data, recording lifecycle, AI orchestration, auditability, and operational monitoring.

External systems may provide identity, telephony, storage, AI inference, messaging, analytics, or other integrations. Their use is subject to explicit architecture and vendor decisions.

---

# 3. Release Scope and Priorities

## 3.1 P0 — Initial pilot baseline

The initial pilot MUST include:

- Tenant and organization creation.
- User authentication and organization membership.
- Role- and permission-based authorization.
- Configurable organization hierarchy sufficient for pilot organizations.
- Web management application.
- Android employee application.
- Core CRM entities and workflows.
- Lead, contact, account/customer, opportunity/deal, activity, and task management.
- Recording import and upload lifecycle.
- Recording processing status and failure visibility.
- AI call transcription and core call intelligence, subject to provider and language validation.
- Human review and correction of AI outputs.
- Basic dashboards and operational reports.
- Audit events for security-sensitive and business-critical actions.
- Tenant isolation tests.
- Data retention and deletion controls.
- Background job retries and idempotency.
- Basic observability, error reporting, and support tooling.

## 3.2 P1 — Follow-on capabilities

- Advanced workflow automation.
- More configurable industry-specific modules.
- Advanced sales and service analytics.
- Coaching scorecards and configurable evaluation rubrics.
- Advanced custom fields and validation rules.
- More integration connectors.
- Enhanced bulk import/export and migration tools.
- Advanced notification preferences.
- Additional language and dialect quality improvements.
- More granular manager coaching and team comparisons.

## 3.3 P2 — Later enhancements

- Advanced predictive insights.
- Sophisticated forecasting.
- Advanced AI-assisted workflow suggestions.
- Expanded marketplace or partner integrations.
- Additional mobile platform support.
- Advanced cross-channel customer interaction intelligence.
- More extensive configurable industry templates.

## 3.4 Explicit exclusions from P0

Unless separately approved, the initial release does not promise:

- Universal automatic SIM call recording on every Android device.
- Automatic recording of every call regardless of device, OS, dialer, carrier, or regional restrictions.
- An iOS employee application.
- Autonomous AI actions that change customer records or send customer communications without configured authorization and human control.
- AI-only employee performance, disciplinary, hiring, or termination decisions.
- A fully bespoke application for every industry.
- A microservices architecture or Kubernetes orchestration unless explicitly justified by validated scale or isolation requirements.
- Razorpay commercial billing and subscription workflows, unless commercial billing is explicitly activated for release.
- Unconfirmed technology choices (such as finalized Android framework, exact Gemini model/API, background-processing queue/worker stack, search engine, or observability vendor) prior to approval in the Technology and Architectural Decision Register (Section 24).

---

# 4. Users, Roles, and Permissions

## 4.1 User categories

| Role | Description |
|---|---|
| Organization Owner | Owns the tenant relationship and has the highest organization-level authority |
| Organization Admin | Manages organization configuration, users, roles, and operational settings |
| Manager | Oversees a team, pipeline, assignments, and team performance |
| Supervisor | Reviews work and call intelligence within an assigned scope |
| Employee | Manages assigned customers, leads, tasks, and permitted call workflows |
| Read-only/Auditor | Views permitted records and reports without modifying business data |
| MatriX Super Admin | Restricted internal platform operator with platform-level capabilities |

Role names may be configurable in the future, but permission semantics MUST remain explicit and testable.

## 4.2 Authorization requirements

| ID | Priority | Requirement |
|---|---|---|
| AUTH-001 | P0 | The system MUST authenticate users before granting access to protected application resources. |
| AUTH-002 | P0 | The system MUST authorize each protected action using the user's effective permissions and organization context. |
| AUTH-003 | P0 | A user MUST only access organizations for which they have an active membership or an explicitly authorized platform-level support grant. |
| AUTH-004 | P0 | Organization roles MUST be scoped to an organization and MUST NOT implicitly grant access to another tenant. |
| AUTH-005 | P0 | The system MUST support role-based permissions for create, read, update, delete, assign, export, configure, and review actions where applicable. |
| AUTH-006 | P0 | The system MUST support record-level or team-level scope restrictions for employee and manager access. |
| AUTH-007 | P0 | The system MUST deny access by default when authorization context is missing, invalid, or ambiguous. |
| AUTH-008 | P0 | Permission changes MUST take effect within a defined session/token invalidation policy. |
| AUTH-009 | P0 | Sensitive administrative actions MUST be auditable. |
| AUTH-010 | P0 | MatriX Super Admin access MUST be separate from ordinary tenant roles and protected by stronger operational controls. |
| AUTH-011 | P0 | Support access to tenant data MUST be purpose-limited, authorized, time-bounded where feasible, and audited. |
| AUTH-012 | P1 | The system SHOULD support custom role definitions using a permission catalogue. |
| AUTH-013 | P0 | Authentication MUST be implemented as custom FastAPI authentication in the backend; Supabase Auth MUST NOT replace custom FastAPI authentication. |
| AUTH-014 | P0 | User passwords MUST be hashed using a strong, salted, adaptive password-hashing algorithm and MUST NOT be stored or logged in plaintext. |
| AUTH-015 | P0 | Access and refresh tokens MUST follow separated lifetime, validation, and transport security controls without locking unapproved token-format or session-storage specifics in this SRS. |
| AUTH-016 | P0 | The system MUST support explicit token and session revocation upon logout, password reset, credential rotation, user suspension, or organization membership revocation. |

## 4.3 Minimum permission domains

The permission model SHOULD distinguish at least:

- Organization settings
- User and membership management
- Role and permission management
- CRM records
- Pipeline and stage configuration
- Task and activity management
- Recording access
- AI output review and correction
- Analytics and reports
- Data import and export
- Integration configuration
- Audit log access
- Billing and subscription administration, if introduced
- Platform support operations

## 4.4 Multi-organization membership

A user MAY belong to more than one organization. The active organization context MUST be explicit and MUST be validated on every request. Switching organizations MUST NOT cause data from the previous organization to remain accessible through cached state or stale authorization.

## 4.5 Custom FastAPI authentication boundaries

- Authentication endpoints, credential verification, token issuance, refresh validation, and revocation MUST reside within the FastAPI backend (`Custom FastAPI authentication`).
- Supabase PostgreSQL MAY store authentication identities, credential hashes, memberships, and revocation state via SQLAlchemy, but Supabase Auth MUST NOT be used as a substitute for custom FastAPI authentication.
- The exact token signing format, access/refresh lifetimes, refresh rotation strategy, and privileged-user MFA mechanism remain open for Technical Design Document (TDD) and ADR approval (`DEC-004`).
- All authentication successes, failures, token revocations, password resets, role changes, and privilege-escalation denials MUST generate attributable audit records with correlation IDs and organization context where applicable.

---

# 5. Organization, Hierarchy, and Onboarding

## 5.1 Organization model

An organization represents a tenant boundary. Organization-owned data MUST be associated with exactly one tenant unless a documented global reference-data exception exists.

## 5.2 Hierarchy

The platform MUST support an organization hierarchy suitable for teams, departments, branches, regions, or reporting lines. The hierarchy MUST be configurable enough to support different pilot organizations without requiring code changes for every structural variation.

## 5.3 Requirements

| ID | Priority | Requirement |
|---|---|---|
| ORG-001 | P0 | An authorized owner or platform workflow MUST be able to create an organization. |
| ORG-002 | P0 | Each organization MUST have a stable unique identifier. |
| ORG-003 | P0 | The system MUST store organization status and lifecycle state. |
| ORG-004 | P0 | An organization admin MUST be able to invite or onboard users. |
| ORG-005 | P0 | User membership MUST include organization, role, status, and relevant scope assignments. |
| ORG-006 | P0 | The system MUST support activation, suspension, and deactivation of memberships. |
| ORG-007 | P0 | The system MUST prevent inactive or suspended memberships from accessing tenant resources. |
| ORG-008 | P0 | The system MUST support a configurable hierarchy of teams or equivalent organizational units. |
| ORG-009 | P0 | Managers MUST only view subordinate or assigned team data within their granted scope. |
| ORG-010 | P1 | The system SHOULD support bulk onboarding and membership updates. |
| ORG-011 | P1 | The system SHOULD support hierarchy changes without corrupting historical ownership or audit records. |

## 5.4 Onboarding

Onboarding SHOULD collect only information necessary for account setup, organization membership, and required workflows. The system MUST validate invitations, prevent unauthorized membership creation, and provide a clear state for pending, accepted, expired, revoked, and completed invitations.

---

# 6. Tenant Isolation and Data Access

## 6.1 Core rule

Tenant isolation is a mandatory security property, not merely a user-interface filter. Every tenant-owned operation MUST be scoped and verified at the server or trusted data-access layer.

## 6.2 Requirements

| ID | Priority | Requirement |
|---|---|---|
| TEN-001 | P0 | Every tenant-owned record MUST contain or be unambiguously associated with an organization identifier. |
| TEN-002 | P0 | Every API request accessing tenant data MUST resolve and validate an authorized organization context. |
| TEN-003 | P0 | The server MUST NOT trust a client-supplied organization identifier without membership and permission validation. |
| TEN-004 | P0 | Database queries MUST enforce tenant scope through a centralized and testable data-access policy. |
| TEN-005 | P0 | Background jobs MUST carry an explicit tenant context and MUST validate it before reading or writing tenant data. |
| TEN-006 | P0 | File and recording storage paths or access policies MUST prevent cross-tenant access. |
| TEN-007 | P0 | Search, analytics, exports, caches, and notifications MUST preserve tenant boundaries. |
| TEN-008 | P0 | Real-time subscriptions or event streams MUST authorize tenant and record scope before delivering data. |
| TEN-009 | P0 | Tenant identifiers MUST be included in audit and operational events where appropriate. |
| TEN-010 | P0 | Automated tests MUST attempt cross-tenant access for all major resource categories. |
| TEN-011 | P0 | A missing tenant context MUST result in denial, not fallback to a default organization. |
| TEN-012 | P1 | The system SHOULD support documented platform-level aggregate operations without exposing tenant records unnecessarily. |

## 6.3 Tenant isolation test cases

At minimum, tests MUST verify that:
- A user from Tenant A cannot read, update, delete, export, or infer records belonging to Tenant B.
- A manipulated record ID does not bypass tenant scope.
- A background job cannot process a recording under the wrong tenant.
- A signed file URL cannot be used to access another tenant's file.
- Search and analytics do not return cross-tenant results.
- Cached responses are not reused across organizations.
- Notifications are not delivered to users outside the authorized tenant and scope.

---

# 7. Web Application

## 7.1 Overview

The web application is the primary management workspace for owners, admins, managers, and supervisors. It MUST provide responsive layouts appropriate for supported desktop and tablet viewports.

## 7.2 Confirmed web frontend technology stack

The web application uses the following confirmed frontend stack, hosted on **Vercel**:

- **Framework & language:** Next.js with TypeScript.
- **Styling:** Tailwind CSS.
- **Component foundation:** shadcn/ui.
- **Typography:** Geist.
- **Animation & motion:** GSAP, Lenis, and Framer Motion (Motion).
- **Charts & visualization:** Recharts.

Rendering strategies (SSR/RSC/CSR), client state management, and data-fetching libraries remain implementation design decisions. UI animations and charts MUST respect accessibility needs (`WEB-012`), including reduced-motion preferences and non-color-only status indicators, and MUST NOT bypass server-side authorization or expose privileged secrets (`WEB-010`).

## 7.3 Requirements

| ID | Priority | Requirement |
|---|---|---|
| WEB-001 | P0 | The web application MUST provide authenticated access to authorized organization users. |
| WEB-002 | P0 | The application MUST clearly display the active organization context. |
| WEB-003 | P0 | Users MUST only see navigation items and actions permitted by their effective permissions. |
| WEB-004 | P0 | The application MUST provide CRM record list, detail, create, and edit workflows according to permissions. |
| WEB-005 | P0 | Managers MUST be able to view assigned team work and permitted performance summaries. |
| WEB-006 | P0 | Authorized users MUST be able to review recording processing status and AI outputs. |
| WEB-007 | P0 | The application MUST communicate loading, empty, success, validation, and error states. |
| WEB-008 | P0 | Destructive or irreversible actions MUST require confirmation and appropriate authorization. |
| WEB-009 | P0 | Forms MUST validate required fields and communicate actionable validation errors. |
| WEB-010 | P0 | The application MUST avoid exposing secrets or privileged configuration to the browser. |
| WEB-011 | P1 | The application SHOULD support configurable dashboard widgets and saved views. |
| WEB-012 | P1 | The application SHOULD support accessible keyboard navigation and screen-reader semantics. |

---

# 8. Android Employee Application

## 8.1 Overview

The Android application is the employee-facing workspace for daily CRM activity, assignments, customer information, and authorized recording import/upload workflows.

The confirmed implementation direction is a **native Android approach**, with **Kotlin** identified as a candidate language/framework; final Android framework selection remains **Open** pending technical evaluation (`DEC-001`).

## 8.2 Recording platform limitation and import baseline

**Manual user-selected recording import is the confirmed P0 baseline.** MatriX MUST NOT promise universal automatic SIM call recording or background recording discovery across Android devices. Android recording availability depends on OS version, device manufacturer, dialer, carrier, permissions, regional restrictions, and applicable law. Any future device-specific recording integration MUST be separately validated, explicitly authorized, and clearly disclosed, with manual import always retained as a fallback.

## 8.3 Requirements

| ID | Priority | Requirement |
|---|---|---|
| AND-001 | P0 | Employees MUST be able to authenticate and access only their authorized organization context. |
| AND-002 | P0 | Employees MUST be able to view assigned leads, customers, opportunities, and tasks within their scope. |
| AND-003 | P0 | Employees MUST be able to view permitted customer details and interaction history. |
| AND-004 | P0 | Employees MUST be able to create and update permitted CRM activities. |
| AND-005 | P0 | Employees MUST be able to view task due dates, status, and relevant customer context. |
| AND-006 | P0 | The application MUST provide an authorized recording import/upload workflow. |
| AND-007 | P0 | The application MUST display upload progress and recording processing status. |
| AND-008 | P0 | Interrupted uploads MUST be recoverable or safely restartable without creating uncontrolled duplicates. |
| AND-009 | P0 | The application MUST communicate unsupported recording sources or file formats. |
| AND-010 | P0 | The application MUST NOT imply that a call was recorded when no valid recording is available. |
| AND-011 | P0 | The application MUST protect locally stored authentication material and sensitive cached data. |
| AND-012 | P0 | Logout and membership revocation MUST prevent subsequent access to protected application data. |
| AND-013 | P1 | The application SHOULD support limited offline access to explicitly approved cached data. |
| AND-014 | P1 | The application SHOULD synchronize offline changes with conflict detection and clear user feedback. |
| AND-015 | P1 | The application SHOULD support push notifications for authorized assignments and processing events. |

## 8.4 Mobile usability and compatibility

The application SHOULD minimize repeated data entry, provide clear connectivity feedback, support retry after transient failures, and avoid blocking an employee's workflow while a long-running upload or AI task is processing. Supported audio formats, file size/duration limits, and Android OS/OEM compatibility MUST be validated against the target pilot device matrix before pilot release (Section 17.6).

---

# 9. Recording Intake and Processing Lifecycle

## 9.1 Overview

MatriX MUST manage recordings as governed business data with an explicit lifecycle. A recording's upload state, processing state, AI state, review state, and retention state MUST be distinguishable.

## 9.2 Supported intake and private storage

P0 MUST support authorized manual user-selected audio import from the Android application or another approved upload interface. Uploaded audio recordings and protected recording artifacts MUST be stored in **Supabase Storage using private buckets**, accessed only through server-authorized, tenant-scoped, short-lived signed access or authenticated backend mediation—never public buckets. Additional telephony or device integrations are P1/P2 unless separately approved.

## 9.3 Recording lifecycle

A recording lifecycle SHOULD include states equivalent to:

1. Selected or created locally
2. Upload pending
3. Uploading
4. Uploaded
5. Validation pending
6. Validated
7. Queued for processing
8. Processing
9. AI processing completed
10. Awaiting review, where review is required
11. Reviewed or corrected
12. Failed, with a recoverable or terminal reason
13. Deletion pending
14. Deleted or retention-expired

The implementation MAY use different internal state names, but it MUST preserve equivalent observable lifecycle semantics.

## 9.4 Requirements

| ID | Priority | Requirement |
|---|---|---|
| REC-001 | P0 | Each recording MUST have a stable unique identifier. |
| REC-002 | P0 | Each recording MUST be associated with an organization and an authorized uploader or source. |
| REC-003 | P0 | The system MUST capture relevant metadata, including file type, size, duration when available, upload time, and source. |
| REC-004 | P0 | The system MUST validate file type, size, duration where known, and basic integrity before processing, aligned with supported Gemini audio format limits. |
| REC-005 | P0 | The system MUST reject unsupported or unsafe files with an actionable reason. |
| REC-006 | P0 | Upload operations MUST support retry after transient network failures. |
| REC-007 | P0 | The system MUST prevent duplicate processing caused by repeated upload or job requests. |
| REC-008 | P0 | The system MUST maintain separate upload and processing states. |
| REC-009 | P0 | The system MUST preserve failure reason and relevant diagnostic metadata. |
| REC-010 | P0 | Authorized users MUST be able to see recording status and permitted processing results. |
| REC-011 | P0 | Recording access MUST be tenant-scoped, permission-checked, and served only from private Supabase Storage buckets via authorized short-lived access. |
| REC-012 | P0 | The system MUST enforce configured retention and deletion policies. |
| REC-013 | P0 | Deletion MUST address the recording object and associated derived data according to the approved deletion policy. |
| REC-014 | P0 | The system MUST record audit events for sensitive recording access, review, export, and deletion actions. |
| REC-015 | P1 | The system SHOULD support resumable/chunked upload where justified by file size and network conditions. |
| REC-016 | P1 | The system SHOULD provide recording health metrics such as upload success, processing completion, and failure rate. |
| REC-017 | P1 | The system SHOULD support configurable processing priorities and retention classes. |

## 9.5 Duplicate detection

The system SHOULD use a combination of stable client-generated upload identifiers and server-side metadata or content fingerprints. Duplicate detection MUST avoid incorrectly merging distinct recordings. The exact fingerprinting method is a TDD decision.

## 9.6 Recording consent and lawful use

The organization is responsible for ensuring that its recording practices comply with applicable law, customer commitments, and internal policies. MatriX MUST provide configuration and user-facing mechanisms needed to communicate recording status or consent requirements where applicable. Legal obligations vary by jurisdiction and use case; the product MUST undergo legal review before pilot deployment.

---

# 10. Core Universal CRM

## 10.1 Overview

The CRM MUST provide a common data and workflow foundation across industries. Industry-specific configuration MUST extend or tailor the shared model without fragmenting core identity, ownership, access, audit, and activity concepts.

## 10.2 Core entities

The P0 model MUST support the following concepts:

- **Lead:** a prospective customer or opportunity source requiring qualification.
- **Contact:** a person associated with a customer, organization, or business relationship.
- **Account/Customer:** an individual or organization represented as a customer or business entity.
- **Opportunity/Deal:** a potential commercial or outcome-oriented engagement tracked through a pipeline.
- **Activity:** a recorded interaction or business event, such as a call, meeting, email, note, or visit.
- **Task:** an assigned action with owner, due date, status, and optional relationship to CRM records.
- **Pipeline:** a configurable sequence of stages used to track a process.
- **User/Owner:** the employee or team responsible for a record or activity.

The exact naming shown in the UI MAY be configurable by industry, while the underlying canonical concepts remain stable.

## 10.3 CRM requirements

| ID | Priority | Requirement |
|---|---|---|
| CRM-001 | P0 | Authorized users MUST be able to create, view, update, and archive leads. |
| CRM-002 | P0 | Authorized users MUST be able to create, view, update, and archive contacts. |
| CRM-003 | P0 | Authorized users MUST be able to create, view, update, and archive accounts/customers. |
| CRM-004 | P0 | Authorized users MUST be able to create, view, update, and archive opportunities/deals. |
| CRM-005 | P0 | CRM records MUST support ownership and permitted team assignment. |
| CRM-006 | P0 | CRM records MUST support relevant relationships to other CRM entities. |
| CRM-007 | P0 | The system MUST maintain a chronological activity history for supported CRM records. |
| CRM-008 | P0 | Users MUST be able to create and manage tasks within their permission scope. |
| CRM-009 | P0 | Tasks MUST support owner, status, due date, and relevant record association. |
| CRM-010 | P0 | The system MUST support configurable pipelines and stages for the pilot use cases. |
| CRM-011 | P0 | The system MUST validate stage transitions according to configured rules. |
| CRM-012 | P0 | The system MUST record ownership and important lifecycle changes in the audit/history model. |
| CRM-013 | P0 | The system MUST provide search and filtering for core CRM records. |
| CRM-014 | P0 | The system MUST prevent duplicate creation where a configured duplicate rule identifies a likely match. |
| CRM-015 | P1 | Authorized users SHOULD be able to merge duplicate records while preserving permitted history and relationships. |
| CRM-016 | P1 | The system SHOULD support configurable custom fields with data types and validation. |
| CRM-017 | P1 | The system SHOULD support saved filters and views. |
| CRM-018 | P1 | The system SHOULD support bulk import and export with validation and permission checks. |
| CRM-019 | P1 | The system SHOULD provide configurable record layouts by industry or role. |
| CRM-020 | P2 | The system MAY support advanced relationship graphs and cross-entity automation. |

## 10.4 Data validation and lifecycle

The system MUST validate required fields and configured constraints at the server boundary. Archiving MUST be preferred over destructive deletion for business records where history or auditability must be retained. Deletion behavior MUST follow documented retention and legal requirements.

## 10.5 Industry configuration

The platform SHOULD support configuration of:
- Display terminology for canonical entities.
- Custom fields and validation rules.
- Pipelines and stage names.
- Required fields by stage.
- Activity types.
- Task types and templates.
- Dashboard metrics.
- Workflow triggers and actions.
- Industry-specific forms and record layouts.

Industry configuration MUST NOT bypass tenant isolation, authorization, validation, or audit requirements.

---

# 11. AI Call Intelligence and Governance

## 11.1 Overview and provider strategy

AI call intelligence converts authorized recordings into useful, reviewable information. The system MAY provide transcription, summaries, structured extraction, conversation classification, evaluation, and recommendations.

- **Initial AI provider:** **Google Gemini** is confirmed as the initial AI provider.
- **Speech-to-text approach:** **Gemini audio capabilities** are the confirmed initial speech-to-text approach.
- **Provider-independent abstraction:** All AI and speech-to-text integrations MUST sit behind a provider-independent adapter/port layer so core call-intelligence, CRM, and review logic are NOT tightly coupled to Gemini-specific APIs and additional providers can be introduced without rewriting core business logic.
- **Open validation boundary:** The exact Gemini model/API version, supported audio formats, language/dialect coverage, audio duration/size limits, latency, cost, and quality thresholds remain **Open** validation items (`DEC-006`, `DEC-016`).

AI output is probabilistic and MUST be presented as an assistive result rather than unquestionable fact.

## 11.2 AI capability requirements

| ID | Priority | Requirement |
|---|---|---|
| AI-001 | P0 | The system MUST be able to submit eligible recordings for configured AI processing. |
| AI-002 | P0 | The system MUST associate each AI result with the source recording and organization. |
| AI-003 | P0 | The system MUST preserve processing status and failure reason for each AI task. |
| AI-004 | P0 | The system SHOULD provide transcription for supported languages and audio conditions validated for the pilot. |
| AI-005 | P0 | The system MUST provide a concise call summary when processing succeeds. |
| AI-006 | P0 | The system SHOULD extract configured structured fields, such as customer intent, requirements, objections, commitments, and next steps, when supported by evidence. |
| AI-007 | P0 | The system MUST distinguish extracted facts, model inferences, and recommendations in the user experience or data representation. |
| AI-008 | P0 | AI-generated claims SHOULD link to timestamps, transcript segments, or other source evidence when technically available. |
| AI-009 | P0 | The system MUST communicate uncertainty or missing evidence rather than inventing details. |
| AI-010 | P0 | Authorized users MUST be able to review and correct supported AI outputs. |
| AI-011 | P0 | Corrections MUST be stored separately from the original model output, with reviewer and timestamp. |
| AI-012 | P0 | The system MUST record the AI model/provider configuration and prompt or processing version used for each result. |
| AI-013 | P0 | AI processing MUST respect tenant scope and recording permissions. |
| AI-014 | P0 | AI output MUST NOT autonomously execute consequential actions without an explicitly approved workflow and authorization. |
| AI-015 | P0 | AI output MUST NOT be the sole basis for hiring, firing, discipline, compensation, or other consequential employment decisions. |
| AI-016 | P0 | The system MUST provide a failure state when AI processing is unavailable or unsuccessful. |
| AI-017 | P1 | The system SHOULD support configurable evaluation rubrics and scorecards. |
| AI-018 | P1 | The system SHOULD support organization-specific and industry-specific evaluation criteria. |
| AI-019 | P1 | The system SHOULD support feedback capture to evaluate and improve output quality. |
| AI-020 | P1 | The system SHOULD support controlled prompt/model version experiments with measurable evaluation. |
| AI-021 | P0 | AI and speech-to-text calls MUST invoke a provider-independent internal abstraction layer; core domain logic MUST NOT depend directly on Gemini-specific request/response schemas or SDK types. |
| AI-022 | P0 | Initial Google Gemini transcription and analysis MUST validate audio eligibility, capture provider request/usage metadata, enforce bounded retries, and enter an explicit recoverable or terminal failure state when Gemini is unavailable or rejects an input. |

## 11.3 Evidence and uncertainty

The user interface SHOULD make it possible to determine:
- Which recording and transcript produced the output.
- Which source segment supports a statement.
- Whether a statement is a direct extraction, inference, or recommendation.
- Whether a value is missing, uncertain, or contradicted.
- Whether a human reviewer changed the output.

AI MUST NOT fabricate customer commitments, dates, amounts, names, or next steps when the recording does not support them.

## 11.4 Human review

The system MUST provide a correction and review mechanism for outputs selected for human verification. Review status MUST be distinguishable from processing completion. A human correction MUST NOT silently overwrite the original AI output.

## 11.5 AI quality evaluation

Before pilot release, MatriX MUST define an evaluation dataset representative of pilot languages, accents, recording devices, noise conditions, and conversation types, and MUST validate the selected Gemini model/API against Gemini audio format, duration, language, cost, and quality constraints.

Evaluation SHOULD measure:
- Transcription quality.
- Entity and field extraction accuracy.
- Summary factuality.
- Unsupported-claim rate.
- Evidence-link correctness.
- Task and next-step extraction accuracy.
- Latency.
- Cost per processed minute or recording.
- Failure and retry rates.
- Human correction frequency.

Release thresholds MUST be documented before production pilot use. Thresholds are intentionally not fabricated in this SRS; they must be established using representative pilot data and product risk tolerance.

## 11.6 AI cost and usage controls

| ID | Priority | Requirement |
|---|---|---|
| AIC-001 | P0 | The system MUST record AI usage metrics sufficient to estimate cost by tenant and processing type. |
| AIC-002 | P0 | The system MUST support configurable limits or safeguards against uncontrolled repeated processing. |
| AIC-003 | P0 | Retries MUST be bounded and MUST not create duplicate billable processing without an explicit policy. |
| AIC-004 | P0 | The system MUST expose AI processing failures and usage anomalies to authorized operators. |
| AIC-005 | P1 | The system SHOULD support tenant-level usage budgets and alerts. |
| AIC-006 | P1 | The system SHOULD support configurable model and processing settings subject to validation and audit. |

---

# 12. Analytics, Coaching, and Reporting

## 12.1 Overview

MatriX SHOULD provide role-appropriate visibility into CRM activity, pipeline health, employee workload, call processing, and AI-derived operational indicators.

## 12.2 Requirements

| ID | Priority | Requirement |
|---|---|---|
| ANA-001 | P0 | The web application MUST provide a basic organization dashboard. |
| ANA-002 | P0 | Managers MUST be able to view permitted team-level CRM and task summaries. |
| ANA-003 | P0 | Users MUST only see metrics derived from records within their authorized scope. |
| ANA-004 | P0 | The system MUST distinguish missing data from zero values. |
| ANA-005 | P0 | Reports MUST identify relevant date ranges and filters. |
| ANA-006 | P0 | AI-derived metrics MUST disclose their source and limitations. |
| ANA-007 | P1 | The system SHOULD provide configurable call and conversation evaluation scorecards. |
| ANA-008 | P1 | The system SHOULD support team comparisons where access policy permits. |
| ANA-009 | P1 | The system SHOULD support export of authorized reports. |
| ANA-010 | P2 | The system MAY support advanced forecasting and predictive analytics after validation. |

## 12.3 Responsible use

AI-derived scores MUST NOT be represented as objective truth. Managers SHOULD be shown the evidence, sample size, context, and limitations behind an AI-generated score. The system MUST NOT encourage employment decisions based solely on automated scores.

---

# 13. Workflows, Background Processing, and Notifications

## 13.1 Background work

Long-running operations such as audio processing, Gemini transcription/AI inference, bulk imports, exports, and notification delivery SHOULD execute asynchronously outside interactive FastAPI request handlers.

The specific background-processing queue and worker runtime (with **Redis + Celery** or an evaluated alternative) remains **Open** (`DEC-007`). Regardless of the selected mechanism, workers MUST execute as an isolated processing concern with tenant validation, idempotency, bounded retries, and restart safety.

## 13.2 Requirements

| ID | Priority | Requirement |
|---|---|---|
| JOB-001 | P0 | Long-running processing MUST not depend on a single client request remaining open. |
| JOB-002 | P0 | Background jobs MUST have stable identifiers and observable states. |
| JOB-003 | P0 | Jobs MUST carry validated tenant and actor context where applicable. |
| JOB-004 | P0 | Job execution MUST be idempotent for operations where duplicate execution could corrupt data or create duplicate side effects. |
| JOB-005 | P0 | Transient failures MUST use bounded retry policies. |
| JOB-006 | P0 | Permanent failures MUST become visible terminal states with diagnostic context. |
| JOB-007 | P0 | The system MUST prevent uncontrolled retry loops. |
| JOB-008 | P0 | Jobs MUST be recoverable after worker or process restart. |
| JOB-009 | P0 | External side effects SHOULD use an outbox or equivalent reliable delivery pattern where loss or duplication is material. |
| JOB-010 | P0 | The system MUST record relevant job lifecycle events. |
| JOB-011 | P1 | The system SHOULD support dead-letter handling or an equivalent failed-job review mechanism. |
| JOB-012 | P1 | The system SHOULD support configurable job priority and concurrency controls. |

## 13.3 Notifications and email delivery

**Brevo** is confirmed as the initial email delivery provider. Push and in-app notification delivery mechanisms remain open architecture decisions (`DEC-009`). Notifications MAY be delivered through in-app, push, email, or other approved channels.

Requirements:
- Notifications MUST be sent only to authorized recipients.
- Notification content MUST avoid exposing sensitive data (such as raw transcripts, audio links, or secrets) unnecessarily.
- Delivery failures (including Brevo API errors, bounces, or rate limits) MUST be observable and safely retryable without duplicating messages.
- Repeated job execution MUST NOT cause uncontrolled duplicate notifications.
- User preferences and organization policy SHOULD be respected.
- Critical security notifications MUST follow a defined delivery policy.
- Brevo integration MUST reside behind a replaceable notification adapter with server-side credential storage.

## 13.4 Workflow automation

P0 may include only essential workflow triggers. More advanced configurable workflow builders are P1 unless required by a validated pilot use case. Workflow actions MUST be permission-checked, auditable, and safe to retry.

---

# 14. Data Management and Integrity

## 14.1 Data principles

The system MUST use **Supabase PostgreSQL** as the primary relational database and authoritative source of truth for application data, accessed through **SQLAlchemy** with schema evolution managed by **Alembic**. Media binaries and protected recording files MUST be stored in **Supabase Storage using private buckets** rather than inside PostgreSQL tables.

The system MUST preserve tenant ownership, referential integrity, audit history, and traceability between source recordings and derived AI data.

## 14.2 Requirements

| ID | Priority | Requirement |
|---|---|---|
| DAT-001 | P0 | Primary records MUST use stable identifiers. |
| DAT-002 | P0 | Tenant-owned records MUST be associated with a tenant identifier. |
| DAT-003 | P0 | Relationships MUST enforce valid references and tenant consistency. |
| DAT-004 | P0 | The system MUST validate data at trusted server boundaries. |
| DAT-005 | P0 | Important lifecycle changes MUST preserve actor and timestamp information. |
| DAT-006 | P0 | The system MUST define a consistent time-zone and timestamp storage policy. |
| DAT-007 | P0 | The system MUST define archival, retention, and deletion behavior for each sensitive data class. |
| DAT-008 | P0 | The system MUST prevent unauthorized bulk extraction. |
| DAT-009 | P0 | Data imports MUST provide validation results and row-level error information where feasible. |
| DAT-010 | P0 | Data exports MUST be permission-checked and auditable. |
| DAT-011 | P1 | The system SHOULD support configurable data retention by organization or data category, subject to legal review. |
| DAT-012 | P1 | The system SHOULD support controlled data migration and import reconciliation. |
| DAT-013 | P0 | Supabase PostgreSQL MUST serve as the primary transactional source of truth for CRM, identity, organization, job-metadata, audit, and AI provenance records. |
| DAT-014 | P0 | Backend and worker persistence MUST access PostgreSQL through SQLAlchemy using centralized tenant-scoped data-access patterns and managed connection pooling appropriate for FastAPI and worker concurrency. |
| DAT-015 | P0 | All database schema changes MUST be authored, versioned, and deployed exclusively via Alembic migrations; manual ad hoc production schema changes are prohibited. |
| DAT-016 | P0 | Migration execution MUST enforce safety checks (backward-compatible rollout awareness, forward/rollback verification in staging, and automated CI validation). |
| DAT-017 | P0 | Tenant-scoped indexes and relational foreign-key constraints MUST support core query patterns and prevent cross-tenant entity linkage; backup and point-in-time/snapshot recovery procedures for Supabase PostgreSQL and Supabase Storage MUST be verified before pilot release. |

## 14.3 Data categories

The detailed data classification and retention schedule MUST be finalized before production use. At minimum, the design MUST consider:
- Account and membership data.
- CRM customer and prospect data.
- Call recordings.
- Transcripts.
- AI summaries and extracted fields.
- Human corrections and review metadata.
- Authentication and security events.
- Audit records.
- Operational logs and diagnostic data.
- Integration credentials and secrets.

---

# 15. API and Integration Requirements

## 15.1 API principles

The backend API MUST be implemented in **Python + FastAPI** and MUST be consistent, versionable, authenticated via custom FastAPI authentication, authorized, tenant-scoped, and documented (e.g., via FastAPI OpenAPI schema contracts).

## 15.2 Requirements

| ID | Priority | Requirement |
|---|---|---|
| API-001 | P0 | Protected APIs MUST require valid authentication. |
| API-002 | P0 | APIs MUST enforce authorization on the server. |
| API-003 | P0 | APIs MUST validate tenant context and resource ownership. |
| API-004 | P0 | APIs MUST validate request payloads and return structured validation errors. |
| API-005 | P0 | APIs MUST avoid exposing internal stack traces or secrets to clients. |
| API-006 | P0 | APIs MUST use consistent error semantics and correlation identifiers. |
| API-007 | P0 | APIs supporting list operations MUST define pagination and filtering behavior. |
| API-008 | P0 | APIs that may be retried by clients MUST define idempotency behavior where appropriate. |
| API-009 | P0 | Upload APIs MUST validate file metadata and authorization before accepting content. |
| API-010 | P0 | Integration credentials MUST be stored and accessed securely. |
| API-011 | P1 | APIs SHOULD support explicit versioning and deprecation policy. |
| API-012 | P1 | The system SHOULD provide integration health and failure visibility. |

## 15.3 Integration boundaries

Confirmed and potential integration categories include:
- **AI inference and speech-to-text:** Google Gemini (confirmed initial provider via provider-independent abstraction).
- **Object/file storage:** Supabase Storage with private buckets (confirmed).
- **Email notifications:** Brevo (confirmed initial email provider).
- **Commercial billing and payments:** Razorpay (confirmed for planned commercial release; excluded from MVP/P0 unless commercial billing is explicitly activated).
- **Authentication:** Custom FastAPI authentication (confirmed; external IdPs/MFA remain optional future considerations under `DEC-004`).
- **Push notifications, telephony/recording sources, analytics, external CRM/business systems:** Subject to open architecture and pilot approval.

No additional third-party vendor is mandated by this SRS unless separately approved in the Technology and Architectural Decision Register (Section 24).

## 15.4 Email and planned payment integration requirements

| ID | Priority | Requirement |
|---|---|---|
| INT-001 | P0 | Transactional and operational emails (invitations, password resets, security notices, workflow alerts) MUST integrate with Brevo through a server-side adapter with no client-exposed API keys. |
| INT-002 | P1 / Conditional | When commercial billing is activated, payment and subscription workflows MUST integrate with **Razorpay**; Razorpay MUST NOT be an MVP/P0 blocking dependency while billing is inactive. |
| INT-003 | P1 / Conditional | When Razorpay is active, payment outcomes MUST be verified server-side (signature/API verification) and MUST NOT trust client-returned payment states alone. |
| INT-004 | P1 / Conditional | Razorpay webhooks MUST validate cryptographic webhook signatures, reject unverified payloads, and process events idempotently to prevent duplicate subscription or credit updates. |
| INT-005 | P1 / Conditional | Payment credentials, webhook secrets, and billing event logs MUST be stored securely, scoped to the owning tenant, and audited for every state transition. |

---

# 16. Security and Privacy

## 16.1 Security objectives

MatriX MUST protect confidentiality, integrity, and availability of tenant and platform data. Security controls MUST apply to web, Android, APIs, storage, background jobs, integrations, and operational tooling.

## 16.2 Requirements

| ID | Priority | Requirement |
|---|---|---|
| SEC-001 | P0 | All production traffic MUST use encrypted transport. |
| SEC-002 | P0 | Passwords, tokens, and secrets MUST NOT be stored in plaintext. |
| SEC-003 | P0 | Authentication credentials and refresh mechanisms MUST follow a documented secure lifecycle. |
| SEC-004 | P0 | Authorization MUST be enforced server-side for every protected operation. |
| SEC-005 | P0 | Secrets MUST NOT be committed to source control or exposed in client bundles. |
| SEC-006 | P0 | Sensitive data MUST be protected at rest using controls appropriate to the selected infrastructure. |
| SEC-007 | P0 | File access MUST use authorization checks and appropriately scoped access mechanisms. |
| SEC-008 | P0 | The system MUST validate and constrain uploaded files. |
| SEC-009 | P0 | The system MUST protect against common web and API security risks. |
| SEC-010 | P0 | Administrative and security-sensitive actions MUST be audited. |
| SEC-011 | P0 | The system MUST provide a process for credential rotation and revocation. |
| SEC-012 | P0 | The system MUST support account and membership deactivation. |
| SEC-013 | P0 | The system MUST define incident response and security escalation procedures before production use. |
| SEC-014 | P0 | The system MUST define backup and recovery controls for critical data. |
| SEC-015 | P0 | The system MUST provide data deletion and retention mechanisms consistent with approved policy. |
| SEC-016 | P1 | The system SHOULD support stronger authentication controls for privileged users. |
| SEC-017 | P1 | The system SHOULD support periodic access reviews for privileged and support roles. |
| SEC-018 | P0 | Environment-specific secrets (FastAPI signing keys, Supabase credentials, Gemini API keys, Brevo keys, and Razorpay secrets when activated) MUST be managed via secure platform secret storage across Vercel, Render, and worker runtimes, never committed to source control or exposed to Next.js/Android client bundles. |
| SEC-019 | P0 | Authentication events (sign-in, failure, token refresh, token revocation), authorization denials, role/permission edits, and privileged support grants MUST be logged to an immutable, tenant-attributed audit trail. |

## 16.3 Privacy requirements

- Data collection MUST be limited to legitimate product and operational purposes.
- Recording and transcript access MUST be restricted to authorized users.
- The organization MUST be able to understand applicable recording and consent obligations.
- Retention periods MUST be defined and enforced.
- Deletion workflows MUST consider recordings, transcripts, derived AI outputs, indexes, caches, and backups according to the approved policy.
- Sensitive content SHOULD be minimized in logs, notifications, and analytics.
- Data processing by external providers MUST be reviewed for contractual, privacy, and security implications.
- The product MUST provide clear disclosures about AI-generated content and its limitations.

## 16.4 Audit requirements

Audit records SHOULD include:
- Actor and organization.
- Action and target resource.
- Timestamp.
- Result or outcome.
- Relevant request/correlation identifier.
- Context necessary for security investigation.

Audit records MUST be protected against unauthorized modification and access. The exact immutability and retention implementation is a TDD/operations decision.

---

# 17. Non-Functional Requirements

## 17.1 Performance

| ID | Priority | Requirement |
|---|---|---|
| NFR-PERF-001 | P0 | Common interactive CRM actions SHOULD complete within an agreed response-time budget under the pilot's expected load. |
| NFR-PERF-002 | P0 | Long-running AI and media operations MUST be asynchronous and expose status. |
| NFR-PERF-003 | P0 | List and search endpoints MUST use bounded result sizes and pagination. |
| NFR-PERF-004 | P1 | Performance budgets MUST be measured using representative pilot data and traffic. |

Numerical latency targets MUST be agreed during technical design and pilot planning rather than invented without workload evidence.

## 17.2 Availability and reliability

| ID | Priority | Requirement |
|---|---|---|
| NFR-REL-001 | P0 | The system MUST fail gracefully when an external provider is unavailable. |
| NFR-REL-002 | P0 | Failed uploads and jobs MUST have a defined retry or recovery path. |
| NFR-REL-003 | P0 | A worker restart MUST NOT corrupt recording or CRM lifecycle state. |
| NFR-REL-004 | P0 | Critical data MUST be backed up according to an approved schedule and recovery objective. |
| NFR-REL-005 | P1 | Availability, recovery time, and recovery point objectives SHOULD be defined before production scale-up. |

## 17.3 Scalability

The architecture SHOULD support horizontal growth of stateless application workloads and independent scaling of media/AI processing where justified. Initial deployment MAY use a modular monolith with clearly separated modules and asynchronous workers. This is a recommendation for TDD evaluation, not a binding architecture decision.

## 17.4 Maintainability

- Modules MUST have clear responsibilities and interfaces.
- Business rules MUST not be duplicated across clients.
- Configuration MUST be separated from source code.
- Database changes MUST be versioned and deployable.
- Critical workflows MUST have automated tests.
- API and domain behavior MUST be documented.

## 17.5 Usability and accessibility

- Core employee workflows SHOULD minimize unnecessary steps.
- Error messages MUST explain what failed and what the user can do next.
- Status labels MUST be understandable and consistent.
- Important actions MUST not rely only on color.
- Web experiences SHOULD support keyboard navigation and accessible semantics.
- Mobile experiences SHOULD account for small screens and intermittent connectivity.

## 17.6 Compatibility

Supported Android versions, device classes, browsers, and minimum hardware requirements MUST be documented before pilot release. Compatibility MUST be tested against the actual pilot device matrix.

---

# 18. Error Handling and Recovery

## 18.1 General behavior

The system MUST distinguish validation errors, authorization failures, missing resources, rate limits, transient infrastructure failures, provider failures, and permanent processing failures.

## 18.2 Requirements

| ID | Priority | Requirement |
|---|---|---|
| ERR-001 | P0 | User-facing errors MUST be actionable and MUST NOT reveal secrets or internal stack traces. |
| ERR-002 | P0 | Each failed asynchronous operation MUST expose a meaningful state and safe retry behavior. |
| ERR-003 | P0 | The system MUST use bounded retry policies with backoff for transient failures. |
| ERR-004 | P0 | Non-retryable failures MUST not be retried indefinitely. |
| ERR-005 | P0 | Repeated requests MUST not create duplicate business side effects. |
| ERR-006 | P0 | The system MUST preserve enough diagnostic context for authorized troubleshooting. |
| ERR-007 | P0 | The system MUST correlate client-visible errors with server-side logs where feasible. |
| ERR-008 | P1 | Authorized operators SHOULD be able to reprocess eligible failed jobs safely. |

## 18.3 Recovery

Recovery procedures MUST define how to handle:
- Interrupted uploads.
- Stuck processing jobs.
- AI provider outages.
- Notification delivery failures.
- Worker restarts.
- Partial imports.
- Failed data migrations.
- Storage access failures.
- Accidental deletion or corruption.

Recovery operations MUST preserve tenant context and auditability.

---

# 19. Observability, Audit, and Operations

## 19.1 Observability requirements

| ID | Priority | Requirement |
|---|---|---|
| OPS-001 | P0 | The system MUST produce structured application logs. |
| OPS-002 | P0 | Logs MUST include correlation identifiers for relevant requests and jobs. |
| OPS-003 | P0 | Logs MUST avoid unnecessary sensitive customer content and secrets. |
| OPS-004 | P0 | The system MUST monitor application errors and critical background job failures. |
| OPS-005 | P0 | The system MUST expose recording upload and processing health. |
| OPS-006 | P0 | The system MUST track AI usage and processing failures. |
| OPS-007 | P0 | The system MUST provide an operational method to identify stuck or repeatedly failing jobs. |
| OPS-008 | P0 | Security-relevant events MUST be auditable. |
| OPS-009 | P1 | The system SHOULD provide tenant-aware operational dashboards without exposing cross-tenant customer data. |
| OPS-010 | P1 | The system SHOULD support alert thresholds for critical failure rates and usage anomalies. |

## 19.2 Operational readiness

Before pilot launch, the team MUST document:
- Deployment and rollback procedure.
- Environment and secret management.
- Database migration procedure.
- Backup and restore procedure.
- Incident response contacts and escalation.
- Provider outage handling.
- Data deletion and retention operations.
- Tenant suspension and reactivation.
- Support access controls.
- AI usage and cost monitoring.
- Recording processing recovery.

---

# 20. Technology Stack, System Architecture, and Deployment

## 20.1 Technology Stack

| Layer | Selected Technology | Purpose | Decision Status | Relevant Constraints | Open Validation Requirements |
|---|---|---|---|---|---|
| Web frontend | Next.js + TypeScript | Management, admin, review, and analytics web workspace | **Confirmed** | Server authorization remains authoritative; no secrets in browser bundles | Rendering/state/data-fetching architecture in TDD |
| Styling | Tailwind CSS | Utility-first styling for web UI | **Confirmed** | Consistent design tokens and responsive desktop/tablet support | Accessibility contrast and theme conventions |
| Component foundation | shadcn/ui | Accessible UI primitives and form/dialog components | **Confirmed** | Must uphold keyboard navigation and screen-reader semantics (`WEB-012`) | Component customization conventions |
| Typography | Geist | Primary web UI typography | **Confirmed** | Consistent legibility across tables, transcripts, and dashboards | Fallback font stack and localization script checks |
| Animation | GSAP, Lenis, Framer Motion (Motion) | Micro-interactions, transitions, and scroll/motion ergonomics | **Confirmed** | Must respect `prefers-reduced-motion` and not block core workflows | Performance impact on low-power devices |
| Charts | Recharts | Scoped CRM and operational dashboards/visualizations | **Confirmed** | Must clearly distinguish zero, incomplete, stale, and estimated data (`ANA-004`, `ANA-006`) | Accessibility labeling and large-dataset rendering |
| Backend API | Python + FastAPI | Authoritative REST/HTTP API, business logic orchestration, validation, OpenAPI contracts | **Confirmed** | Modular monolith architecture; keep long-running media/AI work async | Python/FastAPI version pin, concurrency & worker integration |
| Authentication | Custom FastAPI authentication | Credential verification, access/refresh token issuance, revocation, RBAC/tenant checks | **Confirmed** | MUST NOT be replaced with Supabase Auth; server-side enforcement only | Token format, TTL/rotation, revocation store, privileged MFA (`DEC-004`) |
| Primary database | Supabase PostgreSQL | Primary relational source of truth for CRM, identity, orgs, audit, job metadata, AI provenance | **Confirmed** | Strict tenant isolation; no raw audio binaries in relational tables | Connection pooling, RLS vs centralized repo tenancy policy (`DEC-003`) |
| ORM | SQLAlchemy | Typed data access, unit-of-work transactions, tenant-scoped query enforcement | **Confirmed** | Centralized tenant-context query discipline; avoid unscoped raw queries | Async/sync engine pattern and pool sizing (`DEC-003`) |
| Database migrations | Alembic | Versioned, repeatable database schema migrations | **Confirmed** | Single migration ownership; no manual ad hoc production schema changes | Forward/rollback verification policy in CI/staging |
| File / audio storage | Supabase Storage (private buckets) | Storage of uploaded call recordings and protected media/export artifacts | **Confirmed** | Private buckets only; tenant-scoped object keys and short-lived authorized access | Signed URL TTLs, chunked/multipart thresholds, lifecycle automation (`DEC-005`) |
| AI provider | Google Gemini | Call summarization, structured extraction, classification, and assistive recommendations | **Confirmed** (initial provider) | Must sit behind a provider-independent adapter; outputs are assistive & evidence-linked | Exact Gemini model/API version, latency, cost, and quality thresholds (`DEC-006`, `DEC-016`) |
| Speech-to-text | Gemini audio capabilities | Transcription and audio-to-text processing for eligible recordings | **Confirmed** (approach) | Audio processing must remain asynchronous; no fabrication on unclear audio | Supported audio formats, languages/accents, file/duration limits, cost, WER (`DEC-006`, `DEC-016`) |
| Frontend hosting | Vercel | Managed hosting and CI/CD preview/production delivery for Next.js web app | **Confirmed** | Environment isolation; no backend DB credentials or AI keys exposed to client | Region selection and environment secret governance (`DEC-008`) |
| Backend hosting | Render | Managed hosting for the Python + FastAPI backend service | **Confirmed** | Environment separation (dev/staging/prod); secret management outside source control | Instance sizing, health checks, worker co-location vs separation (`DEC-008`) |
| Email | Brevo | Initial transactional and operational email delivery | **Confirmed** (initial provider) | Behind replaceable notification adapter; minimize sensitive content in emails | Domain authentication (SPF/DKIM/DMARC), bounce handling, rate limits (`DEC-009`) |
| Payments & billing | Razorpay | Planned commercial subscription/payment gateway | **Confirmed** (for planned commercial release) | NOT an MVP/P0 dependency unless billing is activated; server-side verification & idempotent webhooks | Commercial activation timing, plans/metering, webhook reconciliation (`DEC-018`) |
| Android recording import | Manual user-selected import | P0 baseline recording intake on Android | **Confirmed** (baseline) | No universal SIM call-recording or OS bypass claim; explicit consent/disclosures | Pilot supported audio formats and max file size (`DEC-005`, `DEC-014`) |
| Android framework | Native Android approach (Kotlin candidate) | Employee mobile workspace for CRM and recording import/upload | **Open** | Must share authoritative FastAPI backend; secure local credential storage | Finalize Kotlin/native toolchain and real-device OEM matrix (`DEC-001`) |
| Background processing | Redis + Celery or evaluated alternative | Durable asynchronous execution for transcription, AI extraction, email, deletion, exports | **Open** | Must support idempotency, bounded retries, tenant validation, and restart recovery | Evaluate Redis + Celery vs alternatives against Render/Supabase topology (`DEC-007`) |
| Real-time, search, observability, push | To be selected | Live job status UX, CRM search, telemetry/alerting, mobile push | **Open** | Must preserve tenant isolation and data minimization | Resolve via TDD/ADRs (`DEC-009`–`DEC-012`) |

## 20.2 System Architecture

MatriX SHOULD use a **modular monolith** backend architecture with clear domain boundaries and separately runnable **asynchronous background workers** sharing domain modules. The initial architecture MUST remain modular and maintainable and MUST NOT introduce microservices or Kubernetes without an explicitly justified scale, isolation, or independent-deployment requirement.

```mermaid
flowchart LR
    Owner[Owner / Admin / Manager] --> Web[Web App: Next.js + TS\nTailwind, shadcn/ui, Geist, Recharts\nHosted on Vercel]
    Employee[Employee] --> Android[Android App: Native Approach\nKotlin Candidate - OPEN\nManual Recording Import]
    Owner & Employee --> API

    subgraph BackendHosting[Backend Hosting: Render]
        API[FastAPI Backend\nCustom FastAPI Auth + RBAC\nSQLAlchemy + Alembic]
        Worker[Background Workers\nQueue/Runtime OPEN:\nRedis + Celery or Alternative]
    end

    API --> PG[(Supabase PostgreSQL\nPrimary Source of Truth)]
    API --> Storage[(Supabase Storage\nPrivate Buckets)]
    API --> Jobs[Durable Queue / Outbox\nTechnology OPEN]
    Jobs --> Worker
    Worker --> PG
    Worker --> Storage
    Worker --> AIAdapter[Provider-Independent AI Adapter]
    AIAdapter --> Gemini[Google Gemini + Gemini Audio STT\nModel/API Validation OPEN]
    Worker --> EmailAdapter[Notification Adapter]
    EmailAdapter --> Brevo[Brevo Email]
    API -.->|Conditional: Commercial Release Only| Razorpay[Razorpay Payments & Webhooks]
```

Logical backend modules (all sharing the FastAPI modular monolith and Supabase PostgreSQL via SQLAlchemy):
- Identity and custom FastAPI authentication
- Organization, membership, and hierarchy
- Authorization and tenant context enforcement
- Universal CRM (leads, contacts, accounts/customers, opportunities, pipelines, activities, tasks)
- Recording ingestion, validation, and Supabase Storage lifecycle
- AI orchestration (provider-independent port + Gemini adapter) and human review/correction
- Analytics and scoped reporting
- Workflow, background jobs, and notifications (Brevo adapter)
- Audit and restricted platform administration
- Conditional billing/metering module (Razorpay, inactive unless commercial billing is enabled)

## 20.3 Deployment and Infrastructure Requirements

| Component | Deployment / Hosting Target | Operational & Security Requirements |
|---|---|---|
| Web frontend | **Vercel** | Separate development, staging, and production environments; environment-specific public API URLs; zero server-only secrets in browser bundles. |
| Backend API | **Render** | Separate environments; validated startup configuration; TLS in transit; managed health/readiness endpoints; correlation IDs in structured logs. |
| Primary database | **Supabase PostgreSQL** | Dedicated environment isolation; Alembic migration execution gated in release workflow; automated backups and tested restore procedures; connection pooling tuned for FastAPI + workers. |
| Media/object storage | **Supabase Storage** | Private buckets per environment; tenant-scoped object paths; short-lived signed/authorized access; lifecycle deletion coordination. |
| Background workers | **Separately evaluated deployment concern** | Evaluated alongside `DEC-007` (e.g., Render worker service + Redis or alternative); must survive restarts, isolate long-running Gemini/media workloads from interactive FastAPI latency, and enforce bounded retries. |
| Environment config & secrets | Platform secret stores (Vercel, Render, worker host) | No secrets in Git; least-privilege API keys for Supabase, Gemini, Brevo, and Razorpay (when enabled); documented key-rotation runbook. |
| Logging, monitoring & recovery | Stack **Open** (`DEC-012`) | Structured logs without raw audio/transcript PII or secrets; queue backlog, Gemini failure/cost, Brevo bounce, and FastAPI error alerts; documented RTO/RPO and rollback steps. |

## 20.4 Architecture Constraints

- Tenant context MUST propagate through every layer (FastAPI middleware/dependencies, SQLAlchemy queries, Supabase Storage paths, background job payloads, caches, and analytics).
- Authentication MUST use custom FastAPI authentication; Supabase Auth MUST NOT be introduced as an unapproved replacement.
- Business authorization MUST be enforced server-side in FastAPI, never solely in Next.js or Android UI.
- AI and media processing MUST be asynchronous and routed through a provider-independent AI adapter.
- External provider failures (Gemini, Brevo, Supabase Storage, or Razorpay when active) MUST NOT corrupt core CRM data in PostgreSQL.
- Sensitive credentials MUST remain server-side in environment secret stores.
- Domain modules MUST own their data access and invariants; microservices and Kubernetes are prohibited unless justified by a future approved ADR.

---

# 21. Testing and Verification

## 21.1 Test strategy

The project MUST use a layered test strategy covering every confirmed and conditional stack surface:
- **FastAPI backend:** Unit and integration tests for domain invariants, request validation, custom authentication, RBAC/permissions, error envelopes, and SQLAlchemy data access.
- **Next.js frontend:** Component, state, form validation, permission-gating, Recharts empty/incomplete-state rendering, and end-to-end tests across Vercel preview/staging builds.
- **Database migrations:** Automated Alembic forward-upgrade and rollback/re-apply tests against PostgreSQL, plus schema/constraint verification.
- **Authentication and authorization:** Password hashing verification, access/refresh token lifecycle, explicit token revocation, membership deactivation, and negative privilege-escalation tests.
- **Tenant isolation:** Cross-tenant negative tests across FastAPI endpoints, SQLAlchemy/PostgreSQL queries, Supabase Storage private buckets/signed URLs, background jobs, search, analytics, caches, and notifications.
- **AI and Gemini audio transcription:** Contract and mock/sandbox tests for the provider-independent AI adapter, Gemini audio transcription validation across pilot formats/languages/accents, evidence-linking, uncertainty markers, immutable raw output preservation, and Gemini failure/timeout/rate-limit recovery.
- **Android manual recording & upload resilience:** Manual recording import, client/server format/size validation, interrupted upload recovery, duplicate/idempotency handling, and real-device/OS matrix checks.
- **Email and conditional payments:** Brevo email adapter delivery/failure/retry tests; Razorpay server-side payment verification, webhook cryptographic signature rejection/acceptance, and idempotent webhook replay tests (mandatory when commercial billing is activated).
- **Deployment and recovery:** Environment parity checks (Vercel, Render, Supabase), backup and restore drills for PostgreSQL and Storage, worker restart recovery, and load/performance testing at pilot scale.

## 21.2 Minimum test requirements

| ID | Priority | Requirement |
|---|---|---|
| TST-001 | P0 | Every P0 functional requirement MUST have a verification method. |
| TST-002 | P0 | Critical business rules MUST have automated unit or integration tests. |
| TST-003 | P0 | Tenant isolation MUST be tested across APIs, storage, jobs, search, and analytics. |
| TST-004 | P0 | Role and permission boundaries MUST be tested for each major resource category. |
| TST-005 | P0 | Recording upload retry and duplicate handling MUST be tested. |
| TST-006 | P0 | Background job retry, idempotency, and recovery MUST be tested. |
| TST-007 | P0 | AI output MUST be evaluated for factuality and unsupported claims. |
| TST-008 | P0 | AI review and correction MUST preserve original output and reviewer history. |
| TST-009 | P0 | Data retention and deletion workflows MUST be tested. |
| TST-010 | P0 | Critical security controls MUST be tested before pilot deployment. |
| TST-011 | P1 | Supported device and browser combinations SHOULD be covered by a documented compatibility matrix. |
| TST-012 | P1 | Load and performance tests SHOULD represent expected pilot usage. |
| TST-013 | P0 | FastAPI API, Next.js UI, and Alembic forward/rollback migration tests MUST run in automated CI before release. |
| TST-014 | P0 | Custom FastAPI authentication, password hashing, token refresh, and token revocation MUST have automated security and negative-path tests. |
| TST-015 | P0 | Gemini integration and Gemini audio transcription MUST be tested via the provider-independent adapter for supported formats, provider outages/timeouts, and bounded retries. |
| TST-016 | P0 | Brevo email delivery and failure observability MUST be verified against test/sandbox conditions without leaking sensitive payload data. |
| TST-017 | P1 / Conditional | When commercial billing is activated, Razorpay payment verification, webhook signature validation, and webhook idempotency MUST pass automated contract and replay tests. |

## 21.3 Acceptance criteria

A feature is not complete solely because its happy path works. Acceptance MUST include:
- Authorization and negative-path behavior.
- Validation and error states.
- Tenant isolation.
- Audit behavior where applicable.
- Retry and duplicate behavior for asynchronous operations.
- Relevant accessibility and usability checks.
- Observability sufficient to troubleshoot production failures.

---

# 22. Pilot Readiness and Release Gates

The initial pilot MUST NOT be considered ready until all P0 gates below are satisfied.

## 22.1 Product gates

- [ ] Pilot industry/use cases are explicitly defined.
- [ ] Pilot organizations and user roles are identified.
- [ ] Core CRM workflows are validated with representative users.
- [ ] Android device and OS compatibility is documented.
- [ ] Recording intake limitations are clearly communicated.
- [ ] AI outputs are reviewed against representative pilot data.
- [ ] Human correction workflow is usable.
- [ ] Known limitations are documented for pilot users.

## 22.2 Security and privacy gates

- [ ] Tenant isolation tests pass.
- [ ] Role and permission tests pass.
- [ ] Secrets are not exposed in source control or client bundles.
- [ ] Transport and storage protections are configured.
- [ ] Recording access is permission-checked.
- [ ] Retention and deletion policies are approved.
- [ ] Recording consent and privacy responsibilities are reviewed.
- [ ] Support access is restricted and audited.
- [ ] Incident response and escalation are documented.

## 22.3 Reliability and operations gates

- [ ] Upload retry and recovery are tested.
- [ ] Job idempotency and bounded retries are tested.
- [ ] Provider outage behavior is tested.
- [ ] Failed jobs are visible and recoverable where appropriate.
- [ ] Backups and restore procedure are tested.
- [ ] Logs, metrics, and alerts cover critical workflows.
- [ ] Deployment and rollback procedures are documented.
- [ ] AI usage and cost controls are active.

## 22.4 Quality gates

- [ ] P0 requirements have acceptance tests.
- [ ] Critical defects are resolved or formally accepted.
- [ ] AI quality thresholds are defined and met on representative data.
- [ ] Selected Gemini model/API, audio formats, languages, and cost limits are validated.
- [ ] Performance targets are defined and validated at pilot scale.
- [ ] Android, FastAPI, Alembic migration, and Next.js regression tests pass.
- [ ] Data migration and import behavior are verified.
- [ ] If commercial billing is activated, Razorpay verification and webhook idempotency gates pass.

---

# 23. Risks and Controls

| Risk | Impact | Control |
|---|---|---|
| Android call recording restrictions | Inconsistent or unavailable automatic recording | Make manual import the P0 baseline; validate device-specific integrations; disclose limitations |
| Cross-tenant data exposure | Severe privacy and security incident | Centralized tenant scoping, negative tests, storage/job/search isolation |
| AI hallucination or incorrect extraction | Incorrect CRM actions or decisions | Evidence links, uncertainty, human review, correction history, quality evaluation |
| AI cost escalation | Unpredictable operating cost | Usage metering, limits, bounded retries, duplicate prevention, alerts |
| Provider outage | Delayed transcription or processing | Asynchronous jobs, retry policy, visible failure states, provider abstraction where appropriate |
| Over-generalized CRM model | Poor fit for pilot industries | Validate representative workflows; shared core plus configurable industry layer |
| Premature microservices | Operational complexity and slower delivery | Evaluate modular monolith first; extract services only with evidence |
| Recording privacy non-compliance | Legal and reputational risk | Legal review, consent responsibilities, retention/deletion controls, access audit |
| Weak AI evaluation | Poor customer trust and unreliable recommendations | Representative evaluation set, measurable thresholds, human feedback |
| Unclear organization hierarchy | Incorrect access and reporting | Explicit hierarchy model, scoped permissions, test cases |
| Background job duplication | Duplicate AI charges or notifications | Idempotency keys, outbox/equivalent patterns, bounded retries |
| Inadequate observability | Slow incident diagnosis | Structured logs, correlation IDs, metrics, alerts, operational dashboards |

---

# 24. Technology and Architectural Decision Register

This register tracks every confirmed and open technology or architectural decision. Open decisions MUST NOT be treated as settled until resolved and approved in the Technical Design Document (TDD) and corresponding Architecture Decision Record (ADR).

| Decision ID | Technology or Architectural Concern | Current Decision | Status | Reason or Boundary | Remaining Validation or Approval Required |
|---|---|---|---|---|---|
| DEC-001 | Android implementation framework | Native Android approach; **Kotlin** is a candidate | **Open** | Aligns with Android-first employee experience without prematurely locking framework details | Finalize Kotlin/native toolchain and validate pilot OEM/OS device matrix |
| DEC-002 | Backend framework and runtime | **Python + FastAPI** | **Confirmed** | High-productivity typed API, OpenAPI generation, clean modular monolith support | Pin Python/FastAPI versions and worker integration pattern in TDD |
| DEC-003 | Primary database, ORM, and migrations | **Supabase PostgreSQL** + **SQLAlchemy** + **Alembic** | **Confirmed** (stack) / **Open** (tenancy enforcement detail) | Relational integrity, transactional consistency, and controlled migrations; PostgreSQL is source of truth | Finalize connection pooling, RLS vs centralized repository enforcement, and index plan |
| DEC-004 | Authentication architecture | **Custom FastAPI authentication** | **Confirmed** (approach) / **Open** (token/session mechanics) | Full server control over tenant-scoped auth; MUST NOT replace with Supabase Auth | Approve token format, lifetimes, refresh rotation, revocation store, and privileged MFA |
| DEC-005 | File and audio object storage | **Supabase Storage with private buckets** | **Confirmed** | Isolates raw audio from relational DB; enforces private server-authorized access | Define signed URL TTLs, max file sizes, supported formats, and lifecycle deletion jobs |
| DEC-006 | AI provider and speech-to-text | **Google Gemini** + **Gemini audio capabilities** via provider-independent adapter | **Confirmed** (provider & STT approach) / **Open** (model/API) | Unified multimodal audio + extraction start while keeping core logic decoupled from Gemini APIs | Validate exact Gemini model/API, formats, pilot languages/accents, limits, cost, and quality |
| DEC-007 | Background processing and queues | **Redis + Celery** or evaluated alternative | **Open** | Asynchronous media/AI work must be durable, idempotent, and isolated from interactive APIs | Evaluate Redis + Celery vs alternatives for durability, Render compatibility, and ops overhead |
| DEC-008 | Hosting and deployment topology | **Vercel** (web frontend), **Render** (FastAPI backend), **Supabase** (DB & storage); worker hosting open | **Confirmed** (web/API/DB/storage) / **Open** (worker topology & regions) | Managed P0 hosting simplicity without Kubernetes or microservices overhead | Confirm regions/data residency, service tiers, and dedicated worker deployment topology |
| DEC-009 | Email and notifications | **Brevo** (initial email provider); push/in-app channels open | **Confirmed** (initial email) / **Open** (push/in-app) | Reliable transactional email behind replaceable adapter without leaking sensitive content | Configure SPF/DKIM/DMARC, bounce/retry handling, and select push/in-app mechanism |
| DEC-010 | Real-time update mechanism | Polling, SSE, WebSocket, or other approach | **Open** | Needed for non-blocking recording/AI status updates without overengineering | Select based on expected pilot concurrency and Render/Vercel compatibility |
| DEC-011 | Search strategy | PostgreSQL search vs dedicated search index | **Open** | Start simple while preserving strict tenant isolation and deletion propagation | Benchmark PostgreSQL FTS/indexing on pilot CRM volume before adding a separate index |
| DEC-012 | Observability stack | Logs, metrics, tracing, and alerting tools | **Open** | Must trace FastAPI/worker correlation IDs and AI/upload failures without PII leakage | Select telemetry provider(s), retention, and alert thresholds |
| DEC-013 | Data retention schedule | Policy-defined retention and deletion windows | **Open** | Required for audio, transcripts, AI derivatives, audit logs, and backups | Legal/privacy review and approved retention matrix by data class |
| DEC-014 | Recording consent and disclosure model | Organization responsibility with configurable UX disclosures | **Open** | Lawful recording rules vary by jurisdiction and industry use case | Legal/product policy review before pilot launch |
| DEC-015 | Pilot industries and workflows | Candidate segments under discovery validation | **Open** | Validates universal CRM core + configurable layer without assuming universal fit | Complete discovery and approve primary pilot segment(s) |
| DEC-016 | AI quality thresholds | Evaluation metrics and release gates | **Open** | Must not invent accuracy or latency benchmarks without pilot data | Build representative dataset and ratify thresholds for Gemini outputs |
| DEC-017 | Performance and availability targets | Measurable SLO/SLA, RTO, and RPO targets | **Open** | Targets must match actual pilot workload rather than fabricated benchmarks | Define pilot concurrency, audio volume, and ratify SLO/RTO/RPO in TDD |
| DEC-018 | Commercial billing and payments | **Razorpay** (for planned commercial release) | **Confirmed** (planned gateway) / **Open** (activation scope) | Excluded from MVP/P0 dependency unless commercial billing is explicitly activated | Approve commercial activation timing, pricing/metering model, and webhook reconciliation |
| DEC-019 | Custom fields and industry configuration depth | Canonical core + bounded configurable layer | **Open** | Balances multi-industry flexibility against schema/UI complexity | Define P0 vs P1 field types, validation rules, and terminology boundaries |
| DEC-020 | Data migration and import scope | Scoped CSV/import validation and onboarding | **Open** | Needed for pilot customer onboarding without corrupting tenant data | Define initial import sources, mapping rules, and rollback semantics |
| DEC-021 | Web UI styling, design system, motion, and charts | **Tailwind CSS**, **shadcn/ui**, **Geist**, **GSAP**, **Lenis**, **Framer Motion (Motion)**, **Recharts** | **Confirmed** | Standardized modern Next.js + TypeScript UI foundation | Establish accessibility, reduced-motion, and chart incomplete-data UI patterns |
| DEC-022 | Android recording intake baseline | **Manual user-selected recording import** | **Confirmed** | Reliable cross-OEM P0 baseline; avoids impossible universal SIM recording promises | Validate pilot file format list, UX flow, and upload recovery across target devices |

---

# 25. Change Control and Traceability

## 25.1 Change control

Changes to this SRS MUST be reviewed for impact on:
- Product scope and release priority.
- User roles and authorization.
- Tenant isolation.
- Data model and migration.
- API contracts.
- Mobile and web behavior.
- AI quality and cost.
- Security and privacy.
- Testing and acceptance criteria.
- Operational readiness.

Material changes MUST be recorded in the revision history and linked to the relevant requirement identifiers.

## 25.2 Traceability

Each requirement identifier MUST be traceable to:
1. A product objective or source requirement.
2. A design element or technical decision.
3. An implementation task or module.
4. One or more verification tests.
5. Release status.

The implementation team SHOULD maintain a requirements traceability matrix (RTM) in the project repository or delivery system.

## 25.3 Requirement status

Suggested implementation statuses:
- Proposed
- Approved
- Designed
- In Development
- Implemented
- Verified
- Deferred
- Rejected

A requirement MUST NOT be marked Verified solely because code has been merged. Verification evidence is required.

---

# 26. Source Synthesis and Consolidation Notes

This version consolidates the MatriX product baseline with useful engineering practices identified during review of the related SRS documents.

| Source | Contributions incorporated into this baseline |
|---|---|
| MatriX SRS | Authoritative product direction, universal CRM foundation, tenant model, product scope, and MatriX-specific requirements |
| CallSync Technical SRS | Android employee workflows, recording lifecycle, authentication and organization management, security requirements, and acceptance-test discipline |
| SalesLoop SRS | AI evaluation, quality measurement, cost governance, failure recovery, idempotency, and engineering guardrails |
| DialNest Technical SRS | Modular architecture considerations, tenant context propagation, durable background processing, recording lifecycle, recovery, and real-time update considerations |

## 26.1 Consolidation rules

- MatriX remains the authoritative product baseline.
- Useful requirements from related documents are adapted to MatriX rather than copied without context.
- Confirmed v1.2 technology decisions (Next.js + TypeScript, Tailwind CSS, shadcn/ui, Geist, GSAP, Lenis, Framer Motion, Recharts, Python + FastAPI, Custom FastAPI authentication, Supabase PostgreSQL, SQLAlchemy, Alembic, Supabase Storage private buckets, Google Gemini + Gemini audio capabilities, Vercel, Render, Brevo, Razorpay for planned commercial release, and manual user-selected Android recording import) are authoritative baseline constraints.
- Remaining open decisions—including finalized native Android framework (`Kotlin` candidate), exact Gemini model/API validation, background queue/worker mechanism (`Redis + Celery` or alternative), real-time updates, search, observability, push notifications, and non-technical pilot/legal/NFR decisions—MUST remain explicitly open until approved in an ADR/TDD.
- Android automatic call recording is not treated as universally available.
- AI output is treated as assistive, evidence-linked, and reviewable through a provider-independent abstraction.
- Tenant isolation applies across the complete system, not only the API or UI.
- A modular monolith with separate asynchronous workers is the recommended deployment shape; microservices and Kubernetes are excluded unless justified.

## 26.2 Baseline recommendation

Treat this SRS v1.2 as the consolidated, technology-aligned requirements baseline for updating the Technical Design Document (TDD), ADRs, and repository blueprint. The TDD SHOULD resolve the remaining open decisions in Section 24, define the canonical SQLAlchemy/PostgreSQL schema and Alembic migration strategy, specify the custom FastAPI auth lifecycle, document the provider-independent Gemini adapter and Supabase Storage upload/deletion flow, and map all P0 requirements to concrete modules and verification tests.

Do not allow implementation choices from related SRS documents to become MatriX decisions without explicit product and architecture approval.

---

# Appendix A — Minimum P0 Domain Coverage

| Domain | P0 outcome |
|---|---|
| Identity | Secure authentication and membership lifecycle |
| Organization | Tenant setup, roles, teams, and hierarchy |
| Authorization | Server-side role and scope enforcement |
| CRM | Leads, contacts, accounts/customers, opportunities, activities, tasks |
| Android | Employee workflows and authorized recording import |
| Recording | Upload, validation, lifecycle, retry, duplicate protection |
| AI | Transcription/summary/extraction for validated pilot cases, review, correction |
| Analytics | Basic dashboards and scoped summaries |
| Background jobs | Durable status, bounded retries, idempotency, recovery |
| Security | Tenant isolation, protected secrets, audit, retention/deletion |
| Operations | Logs, metrics, failure visibility, backup and recovery |
| Testing | Functional, authorization, tenant isolation, AI quality, reliability |

# Appendix B — Minimum End-to-End Acceptance Scenarios

1. An organization owner creates an organization and invites an administrator.
2. The administrator creates teams and onboards employees with scoped roles.
3. An employee signs in to Android and sees only assigned CRM records and tasks.
4. The employee creates or updates a permitted CRM activity.
5. The employee imports an authorized audio recording.
6. The upload survives a transient network interruption without creating uncontrolled duplicates.
7. The server validates the file and records the upload and processing states.
8. A background worker processes the recording and records success or a meaningful failure.
9. AI output is linked to the source recording and exposes uncertainty or missing evidence.
10. An authorized reviewer corrects an AI field without overwriting the original model output.
11. A manager views permitted team-level CRM and call intelligence summaries.
12. A user from another tenant attempts to access the recording and is denied.
13. A revoked employee attempts to access the organization and is denied.
14. A failed AI job is visible and can be retried according to policy without uncontrolled duplicate processing.
15. An authorized deletion request applies the approved retention/deletion policy to the recording and associated derived data.
16. Operational staff can trace a failed request or job using correlation identifiers without exposing sensitive customer content.

---

**End of MatriX SRS v1.2 — Technology-Aligned Consolidated Baseline**
