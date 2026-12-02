"""Unit tests for typed TRAFFICMIND AI Pydantic schemas."""

import pytest
from pydantic import ValidationError

from app.schemas.traffic import (
    CongestionPrediction,
    RoadId,
    SignalPhase,
    VehicleCounts,
)


def test_road_id_values() -> None:
    """RoadId enum exposes the four expected intersection approaches."""
    assert [r.value for r in RoadId] == ["north", "east", "south", "west"]


def test_vehicle_counts_computes_total_and_rejects_negative() -> None:
    """VehicleCounts computes total accurately and enforces >= 0."""
    counts = VehicleCounts(cars=3, motorcycles=2, buses=1, trucks=1, ambulances=1)
    assert counts.total == 8
    assert counts.model_dump()["total"] == 8

    with pytest.raises(ValidationError):
        VehicleCounts(cars=-1)


def test_congestion_prediction_validates_bounds() -> None:
    """CongestionPrediction enforces 30–60s horizon and [0, 1] scores."""
    pred = CongestionPrediction(
        road_id=RoadId.NORTH,
        horizon_seconds=45,
        predicted_level="moderate",
        congestion_score=0.55,
        confidence=0.8,
    )
    assert pred.horizon_seconds == 45

    with pytest.raises(ValidationError):
        CongestionPrediction(
            road_id=RoadId.NORTH,
            horizon_seconds=15,
            predicted_level="low",
            congestion_score=0.2,
            confidence=0.8,
        )


def test_signal_phase_rejects_conflicting_greens() -> None:
    """SignalPhase validator forbids simultaneous green on NS and EW axes."""
    with pytest.raises(ValidationError):
        SignalPhase(
            phase_id="INVALID",
            state="green",
            active_green_roads=[RoadId.NORTH, RoadId.EAST],
            road_states={
                RoadId.NORTH: "green",
                RoadId.EAST: "green",
                RoadId.SOUTH: "red",
                RoadId.WEST: "red",
            },
            remaining_seconds=5,
            duration_seconds=10,
        )
