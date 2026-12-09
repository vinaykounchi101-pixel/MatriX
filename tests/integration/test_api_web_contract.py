"""Cross-surface integration checks verifying web-compatible FastAPI responses and error contracts."""

from pathlib import Path
import sys

from fastapi.testclient import TestClient

REPO_ROOT = Path(__file__).resolve().parents[2]
API_ROOT = REPO_ROOT / "apps" / "api"
for path in (str(REPO_ROOT), str(API_ROOT), str(API_ROOT / "src")):
    if path not in sys.path:
        sys.path.insert(0, path)

from src.config.settings import Settings  # noqa: E402
from src.entrypoint.app_factory import create_app  # noqa: E402
from src.middleware.auth import get_db_session  # noqa: E402
from tests.conftest import SqliteTestSessionManager  # noqa: E402


def test_web_origin_can_call_health_and_read_error_envelope() -> None:
    settings = Settings(
        _env_file=None,
        APP_NAME="MatriX API Integration",
        APP_ENV="test",
        CORS_ALLOWED_ORIGINS=["http://localhost:3000"],
        DATABASE_URL="postgresql+psycopg://postgres:placeholder@127.0.0.1:5432/matrix_test",
        JWT_SECRET_KEY="matrix-integration-test-only-key-32-chars",
    )
    app = create_app(settings=settings, init_db=False)
    with TestClient(app) as client:
        health_res = client.get(
            "/api/v1/health?verbose=true",
            headers={"Origin": "http://localhost:3000"},
        )
        assert health_res.status_code == 200
        assert health_res.headers.get("access-control-allow-origin") == "http://localhost:3000"
        assert health_res.json()["api_version"] == "v1"

        ready_res = client.get(
            "/api/v1/ready",
            headers={"Origin": "http://localhost:3000"},
        )
        assert ready_res.status_code == 503
        assert ready_res.json()["error"]["code"] == "DATABASE_UNAVAILABLE"

        # Protected Lead endpoint also returns safe 503 envelope when database is unavailable.
        db_down_leads = client.get(
            "/api/v1/leads",
            headers={"Origin": "http://localhost:3000"},
        )
        assert db_down_leads.status_code == 503
        assert db_down_leads.json()["error"]["code"] == "DATABASE_UNAVAILABLE"


def test_web_origin_cookie_auth_and_lead_contract() -> None:
    settings = Settings(
        _env_file=None,
        APP_NAME="MatriX API Integration",
        APP_ENV="test",
        CORS_ALLOWED_ORIGINS=["http://localhost:3000"],
        DATABASE_URL="postgresql+psycopg://postgres:placeholder@127.0.0.1:5432/matrix_test",
        JWT_SECRET_KEY="matrix-integration-test-only-key-32-chars",
    )
    db_manager = SqliteTestSessionManager()
    app = create_app(settings=settings, init_db=False)
    app.dependency_overrides[get_db_session] = db_manager.get_session

    try:
        with TestClient(app) as client:
            origin = "http://localhost:3000"
            unauth = client.get("/api/v1/leads", headers={"Origin": origin})
            assert unauth.status_code == 401
            assert unauth.headers.get("access-control-allow-origin") == origin
            assert unauth.json()["error"]["code"] == "AUTHENTICATION_REQUIRED"

            assert (
                client.post(
                    "/api/v1/auth/register",
                    json={
                        "email": "web-contract@example.com",
                        "full_name": "Web Contract User",
                        "password": "StrongPass123!",
                    },
                    headers={"Origin": origin},
                ).status_code
                == 201
            )
            assert (
                client.post(
                    "/api/v1/auth/login",
                    json={
                        "email": "web-contract@example.com",
                        "password": "StrongPass123!",
                    },
                    headers={"Origin": origin},
                ).status_code
                == 200
            )
            csrf = client.cookies.get("matrix_csrf_token")
            assert csrf

            org = client.post(
                "/api/v1/organizations",
                json={"name": "Web Contract Org", "industry_key": "general"},
                headers={"Origin": origin, "X-CSRF-Token": csrf},
            )
            assert org.status_code == 201
            org_id = org.json()["id"]

            created = client.post(
                "/api/v1/leads",
                json={
                    "first_name": "Contract",
                    "last_name": "Lead",
                    "source": "web",
                    "lead_status": "new",
                },
                headers={
                    "Origin": origin,
                    "X-CSRF-Token": csrf,
                    "X-Organization-ID": org_id,
                },
            )
            assert created.status_code == 201
            lead_id = created.json()["id"]

            listed = client.get(
                "/api/v1/leads",
                headers={"Origin": origin, "X-Organization-ID": org_id},
            )
            assert listed.status_code == 200
            assert listed.json()["total"] == 1
            assert listed.json()["items"][0]["id"] == lead_id
    finally:
        db_manager.dispose()

