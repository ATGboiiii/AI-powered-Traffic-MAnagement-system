"""Custom domain exceptions and FastAPI error handlers."""

from datetime import datetime, timezone

from fastapi import FastAPI, Request, status
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.core.logging import get_logger
from app.schemas.traffic import ErrorResponse

logger = get_logger(__name__)


class TrafficMindError(Exception):
    """Base domain exception for TRAFFICMIND AI."""

    def __init__(self, message: str, status_code: int = status.HTTP_400_BAD_REQUEST) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


class SimulationStateError(TrafficMindError):
    """Raised when a simulation lifecycle operation cannot proceed."""

    def __init__(self, message: str) -> None:
        super().__init__(message, status_code=status.HTTP_409_CONFLICT)


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def register_exception_handlers(app: FastAPI) -> None:
    """Attach standardized JSON exception handlers to the FastAPI application."""

    @app.exception_handler(TrafficMindError)
    async def handle_domain_error(
        request: Request, exc: TrafficMindError
    ) -> JSONResponse:
        logger.warning("Domain error on %s %s: %s", request.method, request.url.path, exc.message)
        payload = ErrorResponse(
            error="domain_error",
            detail=exc.message,
            timestamp_utc=_utc_now(),
        )
        return JSONResponse(status_code=exc.status_code, content=payload.model_dump())

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        logger.warning("Validation error on %s %s: %s", request.method, request.url.path, exc.errors())
        payload = ErrorResponse(
            error="validation_error",
            detail=jsonable_encoder(exc.errors()),
            timestamp_utc=_utc_now(),
        )
        return JSONResponse(
            status_code=getattr(status, "HTTP_422_UNPROCESSABLE_CONTENT", 422),
            content=payload.model_dump(),
        )

    @app.exception_handler(Exception)
    async def handle_unexpected_error(
        request: Request, exc: Exception
    ) -> JSONResponse:
        logger.exception("Unhandled error on %s %s", request.method, request.url.path, exc_info=exc)
        payload = ErrorResponse(
            error="internal_server_error",
            detail="An unexpected server error occurred. Safe simulation fallback remains available.",
            timestamp_utc=_utc_now(),
        )
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=payload.model_dump(),
        )
