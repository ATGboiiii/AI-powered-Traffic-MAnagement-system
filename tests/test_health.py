"""Tests for TRAFFICMIND AI backend health and configuration."""

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app
from app.services.health_service import EDUCATIONAL_SAFETY_NOTICE, build_system_health


def test_build_system_health_returns_expected_fields() -> None:
    """Health service returns typed SystemHealth payload with safe simulation defaults."""
    settings = Settings(app_env="test", operation_mode="simulation", simulation_mode=True)
    result = build_system_health(settings, simulation_running=False)

    assert result.status == "ok"
    assert result.service == "TRAFFICMIND AI"
    assert result.environment == "test"
    assert result.mode == "simulation"
    assert result.simulation_running is False
    assert result.simulation_available is True
    assert result.safety_notice == EDUCATIONAL_SAFETY_NOTICE
    assert result.timestamp_utc


def test_health_and_v1_health_endpoints() -> None:
    """GET /health and GET /api/v1/health respond with HTTP 200 and valid JSON."""
    app = create_app(Settings(app_env="test"))
    with TestClient(app) as client:
        for path in ("/health", "/api/v1/health"):
            response = client.get(path)
            assert response.status_code == 200
            payload = response.json()
            assert payload["status"] == "ok"
            assert payload["service"] == "TRAFFICMIND AI"
            assert payload["simulation_available"] is True
            assert "safety_notice" in payload

        root_response = client.get("/")
        assert root_response.status_code == 200
        assert root_response.json()["health_endpoint"] == "/health"


def test_cors_allows_configured_frontend_origin() -> None:
    """CORS headers permit requests from the local Vite dev server."""
    app = create_app(Settings(app_env="test", cors_origins="http://127.0.0.1:5173"))
    with TestClient(app) as client:
        response = client.get(
            "/health",
            headers={"Origin": "http://127.0.0.1:5173"},
        )
        assert response.status_code == 200
        assert response.headers.get("access-control-allow-origin") == "http://127.0.0.1:5173"
