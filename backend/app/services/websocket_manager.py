"""WebSocket connection manager for live dashboard broadcasting."""

import asyncio
from fastapi import WebSocket

from app.core.logging import get_logger
from app.schemas.traffic import DashboardSnapshot

logger = get_logger(__name__)


class WebSocketManager:
    """Manages active /ws/live clients and broadcasts DashboardSnapshot payloads."""

    def __init__(self) -> None:
        self._connections: set[WebSocket] = set()
        self._lock = asyncio.Lock()

    @property
    def active_connection_count(self) -> int:
        """Return the number of currently connected WebSocket clients."""
        return len(self._connections)

    async def connect(self, websocket: WebSocket) -> None:
        """Accept and register a new WebSocket connection."""
        await websocket.accept()
        async with self._lock:
            self._connections.add(websocket)
        logger.info("WebSocket client connected. active_clients=%d", len(self._connections))

    async def disconnect(self, websocket: WebSocket) -> None:
        """Unregister a WebSocket connection if present."""
        async with self._lock:
            self._connections.discard(websocket)
        logger.info("WebSocket client disconnected. active_clients=%d", len(self._connections))

    async def send_snapshot(self, websocket: WebSocket, snapshot: DashboardSnapshot) -> None:
        """Send a single snapshot to a specific WebSocket client."""
        await websocket.send_json(snapshot.model_dump(mode="json"))

    async def broadcast_snapshot(self, snapshot: DashboardSnapshot) -> None:
        """Broadcast a snapshot to all connected clients, pruning dead sockets."""
        async with self._lock:
            targets = list(self._connections)

        if not targets:
            return

        payload = snapshot.model_dump(mode="json")
        failed: list[WebSocket] = []

        for connection in targets:
            try:
                await connection.send_json(payload)
            except Exception as exc:  # noqa: BLE001
                logger.warning("Failed sending snapshot to WebSocket client: %s", exc)
                failed.append(connection)

        if failed:
            async with self._lock:
                for connection in failed:
                    self._connections.discard(connection)
