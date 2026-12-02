"""Traffic state, simulation control, and manual emergency REST endpoints."""

from fastapi import APIRouter, Depends

from app.schemas.traffic import (
    DashboardSnapshot,
    ManualEmergencyRequest,
    ManualEmergencyResponse,
    SimulationControlResponse,
)
from app.services.dependencies import get_simulation_service
from app.services.simulation_service import TrafficSimulationService

router = APIRouter(prefix="/api", tags=["traffic"])


@router.get(
    "/state",
    response_model=DashboardSnapshot,
    summary="Get current intersection dashboard snapshot",
)
async def get_state(
    simulation_service: TrafficSimulationService = Depends(get_simulation_service),
) -> DashboardSnapshot:
    """Return the latest 4-road metrics, signal state, predictions, and health."""
    return await simulation_service.get_snapshot()


@router.post(
    "/simulation/start",
    response_model=SimulationControlResponse,
    summary="Start live traffic simulation loop",
)
async def start_simulation(
    simulation_service: TrafficSimulationService = Depends(get_simulation_service),
) -> SimulationControlResponse:
    """Start periodic mock traffic simulation and WebSocket broadcasting."""
    return await simulation_service.start()


@router.post(
    "/simulation/stop",
    response_model=SimulationControlResponse,
    summary="Stop live traffic simulation loop",
)
async def stop_simulation(
    simulation_service: TrafficSimulationService = Depends(get_simulation_service),
) -> SimulationControlResponse:
    """Pause periodic traffic simulation safely."""
    return await simulation_service.stop()


@router.post(
    "/emergency/manual",
    response_model=ManualEmergencyResponse,
    summary="Trigger or clear manual ambulance emergency priority",
)
async def trigger_manual_emergency(
    payload: ManualEmergencyRequest,
    simulation_service: TrafficSimulationService = Depends(get_simulation_service),
) -> ManualEmergencyResponse:
    """Activate or clear emergency priority on the specified road approach."""
    return await simulation_service.handle_manual_emergency(payload)
