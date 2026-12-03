"""Unit and integration tests for RoadMetricsEngine and DecisionEngine integration."""

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.intelligence.decision_engine import DecisionEngine
from app.intelligence.road_metrics_engine import (
    RawRoadObservation,
    RoadMetricsEngine,
    classify_density,
    compute_normalized_scores,
)
from app.main import create_app
from app.schemas.traffic import (
    CongestionPrediction,
    EmergencyEvent,
    RoadId,
    SignalPhase,
)


def test_density_classification_boundaries() -> None:
    """Density classification maps normalized scores to LOW, MEDIUM, HIGH, VERY HIGH."""
    assert classify_density(0.0) == "LOW"
    assert classify_density(0.249) == "LOW"
    assert classify_density(0.25) == "MEDIUM"
    assert classify_density(0.549) == "MEDIUM"
    assert classify_density(0.55) == "HIGH"
    assert classify_density(0.799) == "HIGH"
    assert classify_density(0.80) == "VERY HIGH"
    assert classify_density(1.5) == "VERY HIGH"


def test_normalized_scores_clamp_to_zero_one_range() -> None:
    """Q, W, D, and composite_density are always clamped inside [0.0, 1.0]."""
    low = compute_normalized_scores(
        vehicle_count=0,
        queue_length=0,
        avg_wait_seconds=0.0,
        arrival_rate=0.0,
    )
    assert low.queue_score_q == 0.0
    assert low.waiting_score_w == 0.0
    assert low.demand_score_d == 0.0
    assert low.composite_density == 0.0
    assert low.density_category == "LOW"

    high = compute_normalized_scores(
        vehicle_count=100,
        queue_length=50,
        avg_wait_seconds=180.0,
        arrival_rate=5.0,
    )
    assert high.queue_score_q == 1.0
    assert high.waiting_score_w == 1.0
    assert high.demand_score_d == 1.0
    assert high.composite_density == 1.0
    assert high.density_category == "VERY HIGH"

    mid = compute_normalized_scores(
        vehicle_count=12,
        queue_length=10,
        avg_wait_seconds=30.0,
        arrival_rate=0.75,
    )
    assert mid.queue_score_q == 0.5
    assert mid.waiting_score_w == 0.5
    assert mid.demand_score_d == 0.5
    assert mid.composite_density == 0.5
    assert mid.density_category == "MEDIUM"


def test_raw_counts_separate_from_normalized_and_handles_edge_cases() -> None:
    """Handles empty, missing, stale, negative, NaN/Inf, and outlier observations safely."""
    now = 50.0

    def fake_clock() -> float:
        return now

    engine = RoadMetricsEngine(
        history_size=5,
        stale_threshold_seconds=3.0,
        clock=fake_clock,
    )

    metrics = engine.process_observations(
        {
            # Empty road -> fresh + LOW
            RoadId.NORTH: RawRoadObservation(
                vehicle_count=0,
                queue_length=0,
                avg_wait_seconds=0.0,
                arrival_rate=0.0,
                observed_at_monotonic=49.5,
            ),
            # Unusual negative + NaN + outlier values -> sanitized & degraded
            RoadId.EAST: RawRoadObservation(
                vehicle_count=500,  # outlier > 120
                queue_length=-4,    # negative
                avg_wait_seconds=float("nan"),
                arrival_rate=float("inf"),
                observed_at_monotonic=50.0,
            ),
            # Stale frame -> stale quality_status
            RoadId.SOUTH: RawRoadObservation(
                vehicle_count=8,
                queue_length=6,
                avg_wait_seconds=18.0,
                arrival_rate=0.6,
                observed_at_monotonic=40.0,  # age=10s > 3s
            ),
            # RoadId.WEST intentionally missing
        }
    )

    # North: empty road
    n = metrics[RoadId.NORTH]
    assert n.vehicle_counts.total == 0
    assert n.normalized.density_category == "LOW"
    assert n.data_quality.quality_status == "fresh"
    assert n.data_quality.is_available is True

    # East: raw outlier clamped, negative & NaN/Inf sanitized, normalized clamped to [0, 1]
    e = metrics[RoadId.EAST]
    assert e.vehicle_counts.total == 120
    assert e.queue_length == 0
    assert e.avg_wait_seconds == 0.0
    assert e.data_quality.quality_status == "degraded"
    assert "outlier_vehicle_count" in e.data_quality.anomalies_detected
    assert "negative_queue_length" in e.data_quality.anomalies_detected
    assert "non_finite_avg_wait_seconds" in e.data_quality.anomalies_detected
    assert 0.0 <= e.normalized.demand_score_d <= 1.0

    # South: stale frame
    s = metrics[RoadId.SOUTH]
    assert s.data_quality.is_stale is True
    assert s.data_quality.quality_status == "stale"
    assert s.data_quality.freshness_seconds == 10.0

    # West: missing road
    w = metrics[RoadId.WEST]
    assert w.data_quality.is_available is False
    assert w.data_quality.quality_status == "unavailable"
    assert "missing_road_data" in w.data_quality.anomalies_detected


def test_rolling_history_and_decision_engine_integration() -> None:
    """Rolling history stores bounded window and feeds DecisionEngine explanations."""
    engine = RoadMetricsEngine(history_size=3)

    for v in (4, 8, 12, 16):
        roads = engine.process_observations(
            {
                RoadId.NORTH: RawRoadObservation(
                    vehicle_count=v,
                    queue_length=v - 2,
                    avg_wait_seconds=v * 2.0,
                    arrival_rate=0.9,
                ),
                RoadId.EAST: RawRoadObservation(vehicle_count=2, queue_length=1, avg_wait_seconds=3.0, arrival_rate=0.2),
                RoadId.SOUTH: RawRoadObservation(vehicle_count=3, queue_length=2, avg_wait_seconds=4.0, arrival_rate=0.3),
                RoadId.WEST: RawRoadObservation(vehicle_count=1, queue_length=1, avg_wait_seconds=2.0, arrival_rate=0.1),
            }
        )

    history = engine.get_history()
    assert len(history.history[RoadId.NORTH]) == 3  # bounded to history_size=3
    assert roads[RoadId.NORTH].rolling_summary.sample_count == 3
    assert roads[RoadId.NORTH].rolling_summary.rolling_avg_vehicles == 12.0  # mean(8, 12, 16)

    predictions = {
        road: CongestionPrediction(
            road_id=road,
            horizon_seconds=45,
            predicted_level="high" if road == RoadId.NORTH else "low",
            congestion_score=0.75 if road == RoadId.NORTH else 0.2,
            confidence=0.8,
        )
        for road in RoadId
    }
    phase = SignalPhase(
        phase_id="NS_AXIS",
        state="green",
        active_green_roads=[RoadId.NORTH, RoadId.SOUTH],
        road_states={
            RoadId.NORTH: "green",
            RoadId.EAST: "red",
            RoadId.SOUTH: "green",
            RoadId.WEST: "red",
        },
        remaining_seconds=7,
        duration_seconds=10,
    )
    emergency = EmergencyEvent(event_id="e1", active=False)

    explanation = DecisionEngine().evaluate(
        roads=roads,
        predictions=predictions,
        signal_phase=phase,
        emergency=emergency,
    )
    assert sum(explanation.factor_contributions.values()) == 100
    assert "north" in explanation.summary.lower()


def test_api_state_and_metrics_history_include_normalized_scores() -> None:
    """GET /api/state and GET /api/metrics/history expose Q/W/D, density, and rolling history."""
    app = create_app(Settings(app_env="test"))
    with TestClient(app) as client:
        state = client.get("/api/state")
        assert state.status_code == 200
        north = state.json()["roads"]["north"]
        assert "normalized" in north
        assert set(north["normalized"].keys()) == {
            "queue_score_q",
            "waiting_score_w",
            "demand_score_d",
            "composite_density",
            "density_category",
        }
        assert north["normalized"]["density_category"] in {
            "LOW",
            "MEDIUM",
            "HIGH",
            "VERY HIGH",
        }
        assert north["data_quality"]["quality_status"] == "fresh"

        hist = client.get("/api/metrics/history")
        assert hist.status_code == 200
        assert len(hist.json()["history"]["north"]) >= 1
