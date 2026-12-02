"""Health status service for TRAFFICMIND AI."""

from datetime import datetime, timezone

from app.core.config import Settings
from app.schemas.traffic import SystemHealth

EDUCATIONAL_SAFETY_NOTICE = (
    "Educational miniature traffic demonstration only. "
    "Never connect to public-road traffic infrastructure."
)


def build_system_health(
    settings: Settings,
    *,
    simulation_running: bool = False,
    warnings: list[str] | None = None,
) -> SystemHealth:
    """Build the current SystemHealth status payload."""
    active_warnings = list(warnings or [])
    status = "degraded" if active_warnings else "ok"

    return SystemHealth(
        status=status,
        service=settings.app_name,
        version=settings.app_version,
        environment=settings.app_env,
        mode=settings.operation_mode,
        simulation_running=simulation_running,
        simulation_available=settings.simulation_mode,
        camera_status="standby" if settings.operation_mode == "simulation" else "unavailable",
        ml_model_status="standby",
        hardware_status="mock",
        warnings=active_warnings,
        safety_notice=EDUCATIONAL_SAFETY_NOTICE,
        timestamp_utc=datetime.now(timezone.utc).isoformat(),
    )
