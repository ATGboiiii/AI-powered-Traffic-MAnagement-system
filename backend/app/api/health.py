"""Health check API endpoint."""

from fastapi import APIRouter, Depends

from app.core.config import Settings
from app.schemas.traffic import SystemHealth
from app.services.dependencies import get_app_settings, get_simulation_service
from app.services.health_service import build_system_health
from app.services.simulation_service import TrafficSimulationService

router = APIRouter(tags=["health"])


@router.get("/health", response_model=SystemHealth, summary="Backend health check")
def read_health(
    settings: Settings = Depends(get_app_settings),
    simulation_service: TrafficSimulationService = Depends(get_simulation_service),
) -> SystemHealth:
    """Return service readiness, subsystem status, and educational safety notice."""
    return build_system_health(
        settings,
        simulation_running=simulation_service.is_running,
    )
