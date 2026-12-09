"""Application startup, health endpoint, validation, and CORS tests."""

from fastapi.testclient import TestClient

from src.config.settings import Settings
from src.entrypoint.app_factory import create_app


def test_health_endpoint_returns_ok_and_correlation_id(test_settings: Settings) -> None:
    app = create_app(settings=test_settings, init_db=False)
    with TestClient(app) as client:
        response = client.get("/api/v1/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["service"] == "MatriX API Test"
    assert body["environment"] == "test"
    assert body["api_version"] is None
    assert "X-Correlation-ID" in response.headers


def test_health_endpoint_verbose_query(test_settings: Settings) -> None:
    app = create_app(settings=test_settings, init_db=False)
    with TestClient(app) as client:
        response = client.get("/api/v1/health?verbose=true")
    assert response.status_code == 200
    assert response.json()["api_version"] == "v1"


def test_invalid_query_returns_structured_validation_error(test_settings: Settings) -> None:
    app = create_app(settings=test_settings, init_db=False)
    with TestClient(app) as client:
        response = client.get("/api/v1/health?verbose=not-a-bool")
    assert response.status_code == 422
    payload = response.json()
    assert payload["error"]["code"] == "VALIDATION_FAILED"
    assert payload["error"]["correlation_id"]
    assert payload["error"]["details"]["fields"]


def test_cors_allows_configured_origin(test_settings: Settings) -> None:
    app = create_app(settings=test_settings, init_db=False)
    with TestClient(app) as client:
        response = client.options(
            "/api/v1/health",
            headers={
                "Origin": "http://localhost:3000",
                "Access-Control-Request-Method": "GET",
            },
        )
    assert response.status_code == 200
    assert response.headers.get("access-control-allow-origin") == "http://localhost:3000"

