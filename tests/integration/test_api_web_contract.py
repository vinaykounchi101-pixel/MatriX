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

