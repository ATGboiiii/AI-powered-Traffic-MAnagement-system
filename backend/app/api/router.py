"""Root API router aggregating health, REST traffic, vision, and WebSocket endpoints."""

from fastapi import APIRouter

from app.api.health import router as health_router
from app.api.traffic import router as traffic_router
from app.api.vision import router as vision_router
from app.api.ws import router as ws_router

api_router = APIRouter()
api_router.include_router(health_router)
api_router.include_router(health_router, prefix="/api/v1")
api_router.include_router(traffic_router)
api_router.include_router(vision_router)
api_router.include_router(ws_router)
