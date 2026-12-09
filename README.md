# MatriX

**Universal, multi-industry CRM and AI call-intelligence platform.**

- **Web application (`apps/web`):** Management, administration, and review workspace (Next.js + TypeScript, Tailwind CSS, shadcn/ui, Geist).
- **Backend API (`apps/api` + `backend/`):** Modular Python + FastAPI backend with SQLAlchemy, Alembic, and Supabase PostgreSQL.
- **Android employee application (`apps/android`):** Planned in subsequent phases (native Android approach; framework open).

> **Current Stage:** **CRM Slice 3 — Configurable Pipelines & Opportunities** on top of P0/P1 & Slice 1/1A/2/2A/2B (custom FastAPI authentication, multi-tenancy, RBAC including `supervisor` & `auditor`, redacted org audit endpoint, Teams, Accounts, Contacts, Account–Contact relationships, reusable Custom Fields including `opportunity`, Lead Management, configurable CRM-014 duplicate prevention, and Configurable Pipelines & Opportunities; Activities, Tasks, Lead conversion, AI, Android, email, and billing remain out of scope).

## Repository Structure

Aligned with [MatriX_Repository_Folder_Structure_v0.1.md](docs/MatriX_Repository_Folder_Structure_v0.1.md):

```text
matrix/
├── apps/
│   ├── api/                 # FastAPI HTTP transport, config, middleware, routes, tests
│   └── web/                 # Next.js + TypeScript application shell
├── backend/
│   ├── modules/             # Modular domain services & repositories (P0: platform_operations)
│   ├── platform/            # Cross-cutting context, persistence, errors, observability
│   └── migrations/          # Single authoritative Alembic migration ownership
├── docs/                    # PRD, SRS (v1.2), TDD, repository blueprint, and P0 docs
├── tests/
│   └── integration/         # Cross-surface integration checks
├── .editorconfig
├── .env.example
├── .gitattributes
├── .gitignore
└── AGENTS.md
```

## Quick Start (Local Development)

See [docs/architecture/p0-foundation.md](docs/architecture/p0-foundation.md), [docs/architecture/p1-identity-multitenancy.md](docs/architecture/p1-identity-multitenancy.md), [docs/architecture/crm-slice1.md](docs/architecture/crm-slice1.md), [docs/architecture/crm-slice2.md](docs/architecture/crm-slice2.md), [docs/architecture/crm-slice2b.md](docs/architecture/crm-slice2b.md), and [docs/architecture/crm-slice3.md](docs/architecture/crm-slice3.md) for setup, environment variables, database/Alembic commands, testing, and API documentation.

### 1. Backend (`apps/api`)

```powershell
cd apps\api
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
# Edit apps\api\.env with your PostgreSQL DATABASE_URL
.\.venv\Scripts\python.exe -m uvicorn src.main:app --app-dir . --host 127.0.0.1 --port 8000 --reload
```

### 2. Web Frontend (`apps/web`)

```powershell
cd apps\web
npm.cmd install
Copy-Item .env.example .env.local
npm.cmd run dev
```

Open `http://localhost:3000`.

