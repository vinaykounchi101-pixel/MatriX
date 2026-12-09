# MatriX — P0 Engineering Foundation Guide

**Phase:** P0 (Engineering Foundation)  
**Aligned Specifications:** [MatriX_SRS_v1.1_Consolidated_Final.md](../MatriX_SRS_v1.1_Consolidated_Final.md) (v1.2), [MatriX_Repository_Folder_Structure_v0.1.md](../MatriX_Repository_Folder_Structure_v0.1.md) (`MAT-ARCH-001`)

---

## 1. Current Architecture Overview (What Exists in P0)

Only the minimal P0 engineering foundation is implemented:

- **Web Shell (`apps/web/`):** Next.js + TypeScript, Tailwind CSS v4, shadcn/ui-compatible primitives (`Button`, `Card`, `Badge`), Geist & Geist Mono fonts, reusable `AppShell`, loading/empty/error feedback states, validated environment config (`NEXT_PUBLIC_API_BASE_URL`), and a typed `MatrixApiClient` probing `/api/v1/health` and `/api/v1/ready`.
- **FastAPI Backend (`apps/api/`):** Thin transport layer with Pydantic settings validation (`Settings`), `X-Correlation-ID` middleware, environment-driven CORS, centralized JSON error handlers (`ErrorEnvelope`), and `/api/v1/health` + `/api/v1/ready`.
- **Shared Backend Core (`backend/`):**
  - `backend/platform/context/`: `RequestContext` and fail-closed `TenantContext` primitives.
  - `backend/platform/errors/`: Typed `AppError`, `ConfigurationError`, `DatabaseUnavailableError`, `ValidationError`.
  - `backend/platform/observability/`: Structured JSON log formatter with sensitive-field/DSN redaction.
  - `backend/platform/persistence/`: SQLAlchemy `Base` (naming conventions), `DatabaseSessionManager`, pooled PostgreSQL engine lifecycle, and `ping()`.
  - `backend/modules/platform_operations/`: `DatabaseHealthPort`, `SqlAlchemyHealthAdapter`, and `HealthService`.
  - `backend/migrations/`: Single authoritative Alembic environment (`env.py`, `script.py.mako`, empty no-op baseline `20261209_0001_p0_baseline.py`).

No CRM entities, authentication workflows, recording upload/storage, Gemini AI calls, Brevo email, Razorpay billing, background queues, or Android app code exist in P0.

---

## 2. Repository Structure Implemented

```text
matrix/
├── apps/
│   ├── api/
│   │   ├── src/
│   │   │   ├── config/              # Pydantic Settings & startup validation
│   │   │   ├── entrypoint/          # FastAPI app factory & lifespan
│   │   │   ├── middleware/          # Correlation ID & global JSON error handlers
│   │   │   ├── request_validation/  # Pydantic query/request schemas
│   │   │   ├── response_mapping/    # Health, readiness & error response schemas
│   │   │   ├── routes/v1/           # Versioned /api/v1 thin routers
│   │   │   └── main.py
│   │   ├── tests/
│   │   ├── alembic.ini
│   │   ├── pyproject.toml
│   │   ├── requirements.txt
│   │   └── .env.example
│   └── web/
│       ├── public/icons/
│       ├── src/
│       │   ├── app/                 # layout.tsx (Geist), page.tsx, loading.tsx, error.tsx
│       │   ├── components/          # layout/, feedback/, primitives/
│       │   ├── lib/                 # api/client.ts, config/env.ts, utils.ts
│       │   └── types/
│       ├── tests/
│       ├── components.json
│       ├── eslint.config.mjs
│       ├── next.config.ts
│       ├── postcss.config.mjs
│       ├── tsconfig.json
│       ├── vitest.config.ts
│       ├── package.json
│       └── .env.example
├── backend/
│   ├── migrations/                  # Authoritative Alembic migrations
│   ├── modules/platform_operations/ # Health ports, adapters, application service
│   └── platform/                    # context, errors, observability, persistence
├── docs/
│   └── architecture/p0-foundation.md
├── tests/
│   └── integration/
├── .editorconfig
├── .env.example
├── .gitattributes
├── .gitignore
├── AGENTS.md
└── README.md
```

---

## 3. Prerequisites & Runtime Versions

- **Node.js:** `24.19.0+` (with `npm.cmd` on Windows PowerShell if `.ps1` script execution is restricted)
- **Python:** `3.12+`
- **Database:** Supabase PostgreSQL (or local PostgreSQL 15+ for offline/local testing)

---

## 4. Environment Variable Reference

Never commit `.env` or `.env.local`. All templates use placeholders only:

| Variable | Location | Required | Purpose |
|---|---|---|---|
| `APP_NAME` | `apps/api/.env` | Defaulted (`MatriX API`) | Service display name in `/api/v1/health` and OpenAPI |
| `APP_ENV` | `apps/api/.env` | Defaulted (`development`) | `development \| staging \| production \| test` |
| `APP_DEBUG` | `apps/api/.env` | Defaulted (`false`) | FastAPI debug flag |
| `LOG_LEVEL` | `apps/api/.env` | Defaulted (`INFO`) | `DEBUG \| INFO \| WARNING \| ERROR \| CRITICAL` |
| `API_V1_PREFIX` | `apps/api/.env` | Defaulted (`/api/v1`) | Versioned API prefix |
| `CORS_ALLOWED_ORIGINS` | `apps/api/.env` | Defaulted (`http://localhost:3000`) | Comma-separated origins (`*` is rejected) |
| `DATABASE_URL` | `apps/api/.env` | **Required** | `postgresql+psycopg://...` DSN for SQLAlchemy & Alembic |
| `DB_POOL_SIZE` / `DB_MAX_OVERFLOW` / `DB_POOL_TIMEOUT` / `DB_CONNECT_TIMEOUT` / `DB_ECHO` | `apps/api/.env` | Defaulted (`5` / `10` / `30` / `3` / `false`) | SQLAlchemy pool & bounded PostgreSQL connect timeout tuning |
| `SUPABASE_URL` / `SUPABASE_STORAGE_PRIVATE_BUCKET` | `apps/api/.env` | Optional placeholder | Private storage bucket placeholders (inactive in P0) |
| `NEXT_PUBLIC_APP_NAME` | `apps/web/.env.local` | Defaulted (`MatriX`) | Web UI display title |
| `NEXT_PUBLIC_API_BASE_URL` | `apps/web/.env.local` | Defaulted (`http://127.0.0.1:8000`) | FastAPI base URL |

---

## 5. Local Development Setup

### Backend (`apps/api`)

```powershell
cd apps\api
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
# Edit apps\api\.env and set DATABASE_URL to your Supabase PostgreSQL connection string
.\.venv\Scripts\python.exe -m uvicorn src.main:app --app-dir . --host 127.0.0.1 --port 8000 --reload
```

### Web Frontend (`apps/web`)

```powershell
cd apps\web
npm.cmd install
Copy-Item .env.example .env.local
npm.cmd run dev
```

---

## 6. Database & Migration Verification

```powershell
cd apps\api

# Offline SQL preview (no live DB credentials needed)
.\.venv\Scripts\python.exe -m alembic upgrade head --sql

# Migration history
.\.venv\Scripts\python.exe -m alembic history

# Apply migrations to configured PostgreSQL database
.\.venv\Scripts\python.exe -m alembic upgrade head
```

Safe live verification for the owner once `DATABASE_URL` is configured in `apps/api/.env`:
1. Start the FastAPI backend and visit `http://127.0.0.1:8000/api/v1/ready`.
2. Confirm `200 OK` with `{"status": "ready", "database": "connected", ...}`.

---

## 7. Testing & Build Commands

```powershell
# Backend tests (from apps/api/)
.\.venv\Scripts\python.exe -m pytest

# Cross-surface integration contract tests (from repo root)
.\apps\api\.venv\Scripts\python.exe -m pytest tests\integration

# Frontend checks (from apps/web/)
npm.cmd run typecheck
npm.cmd run lint
npm.cmd test
npm.cmd run build
```

---

## 8. Troubleshooting

- **PowerShell blocks `npm` (`PSSecurityException`):** Use `npm.cmd` instead of `npm` in Windows PowerShell.
- **Backend fails immediately with `CONFIGURATION_ERROR`:** Ensure `apps/api/.env` exists and `DATABASE_URL` starts with `postgresql://` or `postgresql+psycopg://`.
- **Frontend shows `NETWORK_UNREACHABLE`:** Confirm FastAPI is running on `NEXT_PUBLIC_API_BASE_URL` and `CORS_ALLOWED_ORIGINS` includes the frontend origin (e.g. `http://localhost:3000`).
- **Readiness returns `503 DATABASE_UNAVAILABLE`:** Expected when PostgreSQL credentials are placeholders or the DB host is unreachable; `/api/v1/health` still returns `200 OK`.

---

## 9. Open Technical Decisions (Unresolved After P0)

- Native Android framework finalization (`Kotlin` candidate, `DEC-001`)
- Background queue/worker runtime (`Redis + Celery` or alternative, `DEC-007`)
- Exact Google Gemini model/API and audio limits (`DEC-006`, `DEC-016`)
- Custom FastAPI token format, lifetimes, revocation store, and privileged MFA (`DEC-004`)
- PostgreSQL RLS vs. centralized SQLAlchemy repository tenant enforcement (`DEC-003`)
- Real-time updates, search, observability, push notifications, retention/consent legal policies (`DEC-009`–`DEC-020`)

---

## 10. P0 Verification & Sign-Off Status (9 December 2026)

| Check / Gate | Status | Notes |
|---|---|---|
| `AGENTS.md` MatriX identity correction | **VERIFIED** | Replaced 4 `SalesLoop` references with `MatriX`; zero `SalesLoop` references remain. |
| Git initialization & ignore rules | **VERIFIED** | `.git` initialized with zero commits/remotes/staged files; `.env`, `.env.local`, `.venv`, `node_modules`, `.next`, and caches confirmed ignored. |
| Backend live HTTP (`/api/v1/health`, `/api/v1/ready`, CORS) | **VERIFIED** | `uvicorn` returned `200` on `/health`, `200` on `OPTIONS` CORS preflight, and `503 DATABASE_UNAVAILABLE` on `/ready` (bounded by `DB_CONNECT_TIMEOUT=3`) with no secret leakage. |
| Frontend live HTTP (`next start`) & Node-to-API fetch | **VERIFIED** | `next start` served `200` HTML shell; Node `fetch` confirmed CORS-allowed `/health` (`200`) and `/ready` (`503`). Full interactive browser click-through was not run separately; `BackendStatusPanel` UI states are verified in Vitest/RTL. |
| Live Supabase PostgreSQL connectivity | **BLOCKED** | No `DATABASE_URL` configured in runtime environment; owner action required to supply `DATABASE_URL` in `apps/api/.env` and verify `GET /api/v1/ready` returns `200` + run `alembic upgrade head`. |
| Alembic offline verification | **VERIFIED** | `alembic history` and `alembic upgrade head --sql` succeeded against `backend/migrations/`. |
| Regression suites (`pytest`, `vitest`, `tsc`, `eslint`, `next build`) | **VERIFIED** | Backend `16 passed`, Integration `1 passed`, Frontend `7 passed`, `tsc`, `eslint`, and `next build` exited `0`. |

