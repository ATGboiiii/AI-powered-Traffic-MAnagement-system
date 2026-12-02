"""Integration tests for REST endpoints and /ws/live WebSocket stream."""

import time

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app


def test_rest_state_simulation_lifecycle_and_manual_emergency() -> None:
    """REST endpoints return valid typed payloads and mutate simulation state."""
    settings = Settings(app_env="test", simulation_tick_seconds=0.1)
    app = create_app(settings)

    with TestClient(app) as client:
        # Initial state
        state_resp = client.get("/api/state")
        assert state_resp.status_code == 200
        state_data = state_resp.json()
        assert set(state_data["roads"].keys()) == {"north", "east", "south", "west"}
        assert set(state_data["predictions"].keys()) == {"north", "east", "south", "west"}
        assert state_data["simulation_running"] is False

        # Start simulation
        start_resp = client.post("/api/simulation/start")
        assert start_resp.status_code == 200
        assert start_resp.json()["status"] == "started"
        assert start_resp.json()["simulation_running"] is True

        # Idempotent second start
        start_again = client.post("/api/simulation/start")
        assert start_again.status_code == 200
        assert start_again.json()["status"] == "already_running"

        time.sleep(0.25)

        # Stop simulation
        stop_resp = client.post("/api/simulation/stop")
        assert stop_resp.status_code == 200
        assert stop_resp.json()["status"] == "stopped"
        assert stop_resp.json()["simulation_running"] is False
        assert stop_resp.json()["tick"] >= 1

        # Trigger manual emergency
        em_resp = client.post(
            "/api/emergency/manual",
            json={"road_id": "west", "active": True, "reason": "API test ambulance"},
        )
        assert em_resp.status_code == 200
        em_data = em_resp.json()
        assert em_data["status"] == "emergency_activated"
        assert em_data["emergency"]["road_id"] == "west"
        assert em_data["snapshot"]["roads"]["west"]["emergency_detected"] is True

        # Invalid road_id returns standardized 422 payload
        bad_resp = client.post(
            "/api/emergency/manual",
            json={"road_id": "diagonal", "active": True},
        )
        assert bad_resp.status_code == 422
        assert bad_resp.json()["error"] == "validation_error"


def test_websocket_live_broadcasts_dashboard_snapshot() -> None:
    """WebSocket /ws/live sends an initial snapshot and broadcasts updates."""
    settings = Settings(app_env="test", simulation_tick_seconds=0.1)
    app = create_app(settings)

    with TestClient(app) as client:
        with client.websocket_connect("/ws/live") as ws:
            initial = ws.receive_json()
            assert set(initial["roads"].keys()) == {"north", "east", "south", "west"}
            assert "signal_phase" in initial
            assert "predictions" in initial
            assert "emergency" in initial
            assert "system_health" in initial
            assert "decision_explanation" in initial

            # Ping/pong check
            ws.send_text("ping")
            pong = ws.receive_json()
            assert pong == {"type": "pong"}

            # Triggering emergency broadcasts an updated snapshot on /ws/live
            client.post(
                "/api/emergency/manual",
                json={"road_id": "north", "active": True, "reason": "WS broadcast check"},
            )
            broadcast = ws.receive_json()
            assert broadcast["emergency"]["active"] is True
            assert broadcast["emergency"]["road_id"] == "north"
