"""Typed schema exports for TRAFFICMIND AI."""

from app.schemas.health import HealthResponse
from app.schemas.traffic import (
    CongestionPrediction,
    DashboardSnapshot,
    DecisionExplanation,
    EmergencyEvent,
    ErrorResponse,
    ManualEmergencyRequest,
    ManualEmergencyResponse,
    RoadId,
    RoadMetrics,
    SignalPhase,
    SimulationControlResponse,
    SystemHealth,
    VehicleCounts,
)

__all__ = [
    "CongestionPrediction",
    "DashboardSnapshot",
    "DecisionExplanation",
    "EmergencyEvent",
    "ErrorResponse",
    "HealthResponse",
    "ManualEmergencyRequest",
    "ManualEmergencyResponse",
    "RoadId",
    "RoadMetrics",
    "SignalPhase",
    "SimulationControlResponse",
    "SystemHealth",
    "VehicleCounts",
]
