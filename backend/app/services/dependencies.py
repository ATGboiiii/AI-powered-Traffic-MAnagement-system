"""FastAPI dependency providers for shared application services."""

from fastapi import HTTPException, Request, WebSocket, status

from app.core.config import Settings
from app.services.simulation_service import TrafficSimulationService
from app.services.vision_service import VisionService
from app.services.websocket_manager import WebSocketManager


def get_app_settings(request: Request) -> Settings:
    """Retrieve application settings stored on app.state."""
    return request.app.state.settings


def get_simulation_service(request: Request) -> TrafficSimulationService:
    """Retrieve the shared TrafficSimulationService instance."""
    service = getattr(request.app.state, "simulation_service", None)
    if service is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Simulation service is not initialized.",
        )
    return service


def get_vision_service(request: Request) -> VisionService:
    """Retrieve the shared VisionService instance."""
    service = getattr(request.app.state, "vision_service", None)
    if service is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Vision service is not initialized.",
        )
    return service


def get_ws_simulation_service(websocket: WebSocket) -> TrafficSimulationService:
    """Retrieve TrafficSimulationService from a WebSocket connection scope."""
    return websocket.app.state.simulation_service


def get_ws_manager(websocket: WebSocket) -> WebSocketManager:
    """Retrieve WebSocketManager from a WebSocket connection scope."""
    return websocket.app.state.ws_manager
