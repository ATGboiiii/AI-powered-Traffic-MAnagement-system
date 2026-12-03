"""FastAPI application entry point for TRAFFICMIND AI."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.router import api_router
from app.core.config import Settings, get_settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import configure_logging, get_logger
from app.services.simulation_service import TrafficSimulationService
from app.services.vision_service import VisionService
from app.services.websocket_manager import WebSocketManager

logger = get_logger(__name__)


def create_app(settings: Settings | None = None) -> FastAPI:
    """Create and configure the FastAPI application instance."""
    resolved_settings = settings or get_settings()
    configure_logging(resolved_settings.log_level)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        ws_manager = WebSocketManager()
        simulation_service = TrafficSimulationService(resolved_settings, ws_manager)
        vision_service = VisionService(resolved_settings)

        app.state.settings = resolved_settings
        app.state.ws_manager = ws_manager
        app.state.simulation_service = simulation_service
        app.state.vision_service = vision_service

        if resolved_settings.auto_start_simulation:
            await simulation_service.start()

        logger.info(
            "TRAFFICMIND AI backend started (env=%s, mode=%s)",
            resolved_settings.app_env,
            resolved_settings.operation_mode,
        )
        try:
            yield
        finally:
            await vision_service.shutdown()
            await simulation_service.shutdown()
            logger.info("TRAFFICMIND AI backend shutdown complete.")

    application = FastAPI(
        title=resolved_settings.app_name,
        version=resolved_settings.app_version,
        description=(
            "Educational miniature smart-city traffic management and "
            "emergency response API."
        ),
        lifespan=lifespan,
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=resolved_settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    register_exception_handlers(application)
    application.include_router(api_router)

    @application.get("/", tags=["meta"])
    def root_info() -> dict[str, str]:
        """Basic service metadata endpoint."""
        return {
            "service": resolved_settings.app_name,
            "version": resolved_settings.app_version,
            "health_endpoint": "/health",
            "state_endpoint": "/api/state",
            "websocket_endpoint": "/ws/live",
        }

    return application


app = create_app()
