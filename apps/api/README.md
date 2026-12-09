# MatriX Backend API (`apps/api`)

HTTP transport entrypoint for MatriX using Python + FastAPI.

- Business logic and persistence live under `../../backend/`.
- Alembic migrations live under `../../backend/migrations/`.
- Run locally from `apps/api/`:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
.\.venv\Scripts\python.exe -m uvicorn src.main:app --app-dir . --host 127.0.0.1 --port 8000 --reload
```

