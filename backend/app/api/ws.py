"""Live WebSocket endpoint broadcasting DashboardSnapshot updates."""

from fastapi import APIRouter, Depends, WebSocket, WebSocketDisconnect

from app.core.logging import get_logger
from app.services.dependencies import get_ws_manager, get_ws_simulation_service
from app.services.simulation_service import TrafficSimulationService
from app.services.websocket_manager import WebSocketManager

logger = get_logger(__name__)

router = APIRouter(tags=["websocket"])


@router.websocket("/ws/live")
async def live_dashboard_stream(
    websocket: WebSocket,
    ws_manager: WebSocketManager = Depends(get_ws_manager),
    simulation_service: TrafficSimulationService = Depends(get_ws_simulation_service),
) -> None:
    """Stream live DashboardSnapshot JSON frames to connected dashboard clients."""
    await ws_manager.connect(websocket)
    try:
        initial_snapshot = await simulation_service.get_snapshot()
        await ws_manager.send_snapshot(websocket, initial_snapshot)

        while True:
            message = await websocket.receive_text()
            if message.strip().lower() == "ping":
                await websocket.send_json({"type": "pong"})
    except WebSocketDisconnect:
        await ws_manager.disconnect(websocket)
    except Exception as exc:  # noqa: BLE001
        logger.warning("WebSocket connection closed with error: %s", exc)
        await ws_manager.disconnect(websocket)
