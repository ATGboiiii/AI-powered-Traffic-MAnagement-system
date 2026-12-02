"""Pydantic schemas for backend health and readiness responses."""

from typing import Literal

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    """Typed health payload returned by the backend health endpoint."""

    status: Literal["ok", "degraded"] = Field(
        description="Overall backend readiness state."
    )
    service: str = Field(description="Service display name.")
    version: str = Field(description="Application semantic version.")
    environment: str = Field(description="Current runtime environment.")
    mode: Literal["simulation", "camera", "hybrid"] = Field(
        description="Configured traffic input mode."
    )
    simulation_available: bool = Field(
        description="Whether fallback simulation mode is enabled."
    )
    safety_notice: str = Field(
        description="Educational miniature safety reminder."
    )
    timestamp_utc: str = Field(description="UTC ISO-8601 timestamp.")
