# AGENTS.md — MatriX

## Project Identity

You are working on **MatriX**, a universal, multi-industry CRM and AI call-intelligence platform.

The system consists of:
- **Web application:** Business owners, administrators and managers.
- **Android application:** Employees.
- **Shared backend and database:** Both applications use the same backend services and data layer.

The product must remain configurable for multiple industries. Do not turn it into a sales-only CRM.

1. Do not change folder structture 
2. Do work Evnironment variable driven
3. Do not push .env file 
4. Do not access .env file 
5. Do not hardcode anything
6. Ask for permission wherever required
7. Before starting any work give me a call "Roger That" 
    and when the work is done give me call "Over n Out"
8. Whenever i say "bye" you have to commit and push everything and update progress file and technical file 
    and also store everything from that session to your own repo memory and after its done say "Signing off".
9. Whenever i say "hi" you have to read and analyze progress and technical files as well as your own repo memory.

## 1. Mandatory Rules

1. Do not change the existing repository folder structure without explicit approval.
2. Follow the approved PRD, SRS, TDD and Design System.
3. Do not access `.env`, `.env.local` or files containing actual secrets.
4. Never hardcode credentials, API keys, passwords, URLs or environment-specific configuration.
5. Use environment variables for configuration.
6. Never commit `.env` files, credentials or secrets.
7. Ask for permission before destructive operations, major architectural changes, database resets or Git push operations.
8. Do not invent requirements, endpoints, database fields or business rules.
9. Inspect existing code and documentation before modifying anything.
10. Before significant changes, explain the intended approach. After completing work, summarize changes and test results.

## 2. Confirmed Technology Stack

| Layer | Technology |
|---|---|
| Web frontend | Next.js + TypeScript |
| Styling | Tailwind CSS |
| Components | shadcn/ui |
| Typography | Geist |
| Animation | GSAP, Lenis, Framer Motion |
| Charts | Recharts |
| Backend | Python + FastAPI |
| Authentication | Custom FastAPI authentication |
| Database | Supabase PostgreSQL |
| ORM | SQLAlchemy |
| Migrations | Alembic |
| File/audio storage | Supabase Storage (private buckets) |
| AI provider | Google Gemini |
| Speech-to-text | Gemini audio capabilities |
| Frontend hosting | Vercel |
| Backend hosting | Render |
| Email | Brevo |
| Payments | Razorpay when billing is activated |

### Unfinalized Decisions

- Android framework: Native Android approach is selected; Kotlin is a candidate, not yet finalized.
- Background processing: Redis + Celery or an evaluated alternative remains undecided.
- Exact Gemini model/API selection requires validation.

Do not treat these open decisions as approved implementation requirements without authorization.

## 3. Architecture Rules

1. Preserve the existing repository architecture and folder structure.
2. Keep the backend modular and maintainable.
3. Keep API routes/controllers thin.
4. Put business logic in services.
5. Put database operations in repositories or the established data-access layer.
6. Keep frontend API communication inside the defined API/service layer.
7. Keep web and Android applications separate while using the shared backend.
8. Enforce tenant context and tenant isolation across APIs, database queries, storage, background jobs, analytics and integrations.
9. Do not introduce microservices, Kubernetes or unnecessary infrastructure without justification and approval.
10. Avoid circular dependencies and unnecessary coupling.

## 4. Authentication and Authorization

1. Use custom FastAPI authentication.
2. Do not replace it with Supabase Auth.
3. Enforce authentication and authorization on protected backend operations.
4. Implement role-based and permission-based access according to the SRS.
5. Enforce tenant boundaries on every relevant operation.
6. Never trust frontend-only permission checks.
7. Protect passwords, tokens, sessions and sensitive user information.
8. Do not expose secrets, tokens or internal authentication details in logs or responses.

## 5. Database Rules

1. Use Supabase PostgreSQL as the primary database.
2. Use SQLAlchemy for ORM operations.
3. Use Alembic for all schema changes.
4. Never modify the database schema manually.
5. Never bypass tenant isolation.
6. Use appropriate indexes, constraints and relationships.
7. Use transactions where data consistency requires them.
8. Do not use floating-point arithmetic for monetary values.
9. Do not add fake, demo or placeholder business data unless explicitly requested.
10. Database migrations must be reviewed and safe to apply.
11. Do not reset, drop or overwrite database data without explicit permission.

## 6. AI and Call Intelligence

1. Use Google Gemini as the initial AI provider.
2. Keep AI integration provider-independent through a clearly defined abstraction layer.
3. Do not couple core business logic directly to Gemini-specific APIs.
4. Keep model selection configurable.
5. Validate supported audio formats, languages, size limits and processing constraints.
6. AI outputs must be reviewable and, where applicable, linked to supporting call evidence.
7. Handle uncertainty instead of presenting unsupported conclusions as facts.
8. Support appropriate failure handling, retries and usage monitoring.
9. Track AI processing status and failures.
10. Do not allow AI to independently make consequential employment or disciplinary decisions.

## 7. Android and Recording Import

1. The Android application is intended for employees.
2. Manual user-selected recording import is the confirmed baseline.
3. Do not assume universal access to SIM call recordings or automatic background recording discovery.
4. Validate audio files before upload.
5. Use private storage and secure upload mechanisms.
6. Handle upload progress, failures, retries and duplicate submissions.
7. Follow Android platform permissions and privacy requirements.
8. Do not implement automatic recording capture without explicit approval and a verified platform-compliant design.

## 8. Storage, Email and Payments

### Storage
- Use Supabase Storage.
- Keep audio recordings and protected files in private buckets.
- Use authorized access mechanisms.
- Never expose private storage credentials or unrestricted public URLs.

### Email
- Use Brevo as the initial email provider.
- Keep email configuration environment-driven.
- Do not hardcode API keys or sender credentials.

### Payments
- Use Razorpay when commercial billing is activated.
- Verify payment events and webhooks on the backend.
- Use idempotency for payment-related operations.
- Never trust payment success based only on frontend responses.

## 9. Code Quality

1. Write readable, maintainable and modular code.
2. Avoid unnecessary dependencies.
3. Do not duplicate constants, validation rules or business logic.
4. Prefer reusable components and utilities.
5. Keep functions and components focused.
6. Follow the language-specific conventions and formatting already established in the repository.
7. Avoid unnecessary abstractions.
8. Handle errors explicitly.
9. Do not silently swallow exceptions.
10. Remove unused code only when it is safe and within the approved task scope.

## 10. API and Validation

1. Validate important data on both frontend and backend.
2. Backend validation is authoritative.
3. Follow API contracts defined in the SRS.
4. Do not invent undocumented endpoints, parameters or response formats.
5. Use consistent error responses and appropriate HTTP status codes.
6. Apply pagination and filtering according to API requirements.
7. Preserve backward compatibility unless a breaking change is approved.
8. Enforce authorization and tenant isolation at the backend.

## 11. UI/UX Rules

1. Follow the approved MatriX Design System.
2. Use Tailwind CSS and existing reusable components.
3. Use shadcn/ui as the component foundation.
4. Use Geist typography.
5. Do not introduce arbitrary colors, spacing or typography values.
6. Do not use unnecessary inline styling.
7. Keep the web and Android experiences appropriate to their different users.
8. Implement loading, empty, success, validation-error and system-error states where required.
9. Ensure responsive layouts and accessibility.
10. Respect reduced-motion preferences.
11. Use animations only when they improve usability or visual communication.

## 12. Security and Privacy

1. Never hardcode secrets or credentials.
2. Never access or commit actual `.env` files.
3. Keep `.env.example` updated with variable names and placeholder values only.
4. Validate and sanitize untrusted input.
5. Apply least-privilege access.
6. Protect recordings and customer information.
7. Do not expose stack traces or internal errors to users.
8. Avoid logging passwords, tokens, API keys or sensitive call content.
9. Follow applicable privacy, consent and data-retention requirements.
10. Treat uploaded recordings and AI-generated information as sensitive data.

## 13. Testing

1. Add tests for important business logic and critical user flows.
2. Test both successful and failure scenarios.
3. Test authentication and authorization.
4. Test tenant isolation.
5. Test database operations and migrations.
6. Test API validation and error handling.
7. Test audio import, upload and processing.
8. Test AI integration failures and retry behavior.
9. Do not consider a feature complete when required tests are missing.
10. Run relevant tests after changes and report their actual results.
11. Never claim tests passed without executing them.

## 14. Scope and Change Management

1. V1 must follow the approved PRD and SRS.
2. Do not implement future-phase features without approval.
3. Do not introduce unnecessary complexity.
4. Do not change the repository structure without approval.
5. Do not modify unrelated modules.
6. Do not silently change existing business logic or API behavior.
7. Do not remove existing project rules unless explicitly instructed.
8. If requirements conflict, stop and explain the conflict before making assumptions.
9. If a requirement is unclear, ask one focused clarification question before proceeding with a potentially irreversible decision.
10. Keep implementation traceable to the approved requirements.

## 15. Git and Session Management

1. Do not commit or push automatically.
2. Commit only when explicitly requested or authorized.
3. Never force-push or rewrite shared Git history without explicit permission.
4. Do not overwrite another person's uncommitted work.
5. Inspect Git status before making changes.
6. Keep progress and technical documentation updated when the task requires it.
7. At the end of a task, report:
   - What changed.
   - Files affected.
   - Tests executed and results.
   - Known issues.
   - Remaining work.

## Final Principle

**Understand the existing implementation first. Follow the approved MatriX requirements. Preserve architecture and data integrity. Make the smallest correct change. Never silently invent decisions or claim work that was not performed.**