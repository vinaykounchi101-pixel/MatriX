# MatriX Database Migrations (`backend/migrations`)

Single authoritative Alembic migration tree for MatriX (Supabase PostgreSQL + SQLAlchemy), aligned with `MAT-ARCH-001`.

## Rules

- Do not create a second Alembic directory inside `apps/api`.
- Do not modify the database schema manually in staging or production.
- `20261209_0001`: P0 empty baseline revision.
- `20261209_0002`: P1 identity & multi-tenant foundation (`users`, `organizations`, `organization_memberships`, `refresh_tokens`, `audit_events`).

## Common Commands (Run from `apps/api/`)

```powershell
# Inspect current migration history
.\.venv\Scripts\python.exe -m alembic history

# Preview SQL without connecting to a live database
.\.venv\Scripts\python.exe -m alembic upgrade head --sql

# Apply migrations to a configured database (requires valid DATABASE_URL)
.\.venv\Scripts\python.exe -m alembic upgrade head
```

