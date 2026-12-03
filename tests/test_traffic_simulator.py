"""Unit tests for the pure TrafficSimulationEngine."""

import pytest

from app.schemas.traffic import RoadId, SimulationPresetId
from app.services.traffic_simulator import (
    SIMULATION_PRESETS,
    TrafficSimulationEngine,
)


ALL_RED = {
    RoadId.NORTH: "red",
    RoadId.EAST: "red",
    RoadId.SOUTH: "red",
    RoadId.WEST: "red",
}

NS_GREEN = {
    RoadId.NORTH: "green",
    RoadId.EAST: "red",
    RoadId.SOUTH: "green",
    RoadId.WEST: "red",
}


def test_reproducible_seed_produces_identical_simulations() -> None:
    """Two engines initialized with the same seed produce identical outputs."""
    engine_a = TrafficSimulationEngine(seed=2026)
    engine_b = TrafficSimulationEngine(seed=2026)

    for _ in range(15):
        metrics_a = engine_a.step(NS_GREEN)  # type: ignore[arg-type]
        metrics_b = engine_b.step(NS_GREEN)  # type: ignore[arg-type]
        assert metrics_a == metrics_b


def test_simulates_all_four_vehicle_types_and_labels_simulated() -> None:
    """Engine simulates cars, motorcycles, buses, and trucks and labels data simulated."""
    engine = TrafficSimulationEngine(seed=99, preset_id=SimulationPresetId.SUDDEN_CONGESTION)
    seen_types = {"cars": False, "motorcycles": False, "buses": False, "trucks": False}

    for _ in range(25):
        metrics = engine.step(ALL_RED)  # type: ignore[arg-type]
        for road in RoadId:
            m = metrics[road]
            assert m.is_simulated is True
            if m.vehicle_counts.cars > 0:
                seen_types["cars"] = True
            if m.vehicle_counts.motorcycles > 0:
                seen_types["motorcycles"] = True
            if m.vehicle_counts.buses > 0:
                seen_types["buses"] = True
            if m.vehicle_counts.trucks > 0:
                seen_types["trucks"] = True

    assert all(seen_types.values()), f"Missing vehicle types: {seen_types}"


def test_vehicles_arrive_on_red_and_leave_only_on_green() -> None:
    """Vehicles accumulate wait time on red/yellow and depart only during green."""
    engine = TrafficSimulationEngine(seed=7, preset_id=SimulationPresetId.HEAVY_NORTH)
    engine.set_arrival_rates(
        {
            RoadId.NORTH: 0.0,
            RoadId.EAST: 0.0,
            RoadId.SOUTH: 0.0,
            RoadId.WEST: 0.0,
        }
    )

    # Step 3 ticks on all-red: zero served, wait increases
    red_metrics = engine.step(ALL_RED)  # type: ignore[arg-type]
    initial_north_queue = red_metrics[RoadId.NORTH].queue_length
    assert red_metrics[RoadId.NORTH].vehicles_served == 0
    assert red_metrics[RoadId.NORTH].waiting_time_seconds > 0
    assert red_metrics[RoadId.NORTH].max_wait_seconds >= red_metrics[RoadId.NORTH].avg_wait_seconds

    yellow_state = {
        RoadId.NORTH: "yellow",
        RoadId.EAST: "red",
        RoadId.SOUTH: "yellow",
        RoadId.WEST: "red",
    }
    yellow_metrics = engine.step(yellow_state)  # type: ignore[arg-type]
    assert yellow_metrics[RoadId.NORTH].vehicles_served == 0

    # Step on NS green: North & South serve vehicles, East & West stay blocked
    green_metrics = engine.step(NS_GREEN)  # type: ignore[arg-type]
    assert green_metrics[RoadId.NORTH].vehicles_served >= 1
    assert green_metrics[RoadId.NORTH].total_served >= 1
    assert green_metrics[RoadId.NORTH].queue_length < initial_north_queue
    assert green_metrics[RoadId.EAST].vehicles_served == 0


def test_all_seven_demonstration_presets_and_rate_validation() -> None:
    """All 7 presets configure expected rates and invalid rates are rejected."""
    assert len(SIMULATION_PRESETS) == 7
    engine = TrafficSimulationEngine(seed=42)

    for preset_id in SimulationPresetId:
        engine.apply_preset(preset_id)
        rates = engine.arrival_rates
        assert set(rates.keys()) == set(RoadId)

    engine.apply_preset(SimulationPresetId.HEAVY_NORTH)
    assert engine.arrival_rates[RoadId.NORTH] > engine.arrival_rates[RoadId.EAST]

    engine.apply_preset(SimulationPresetId.HEAVY_EAST)
    assert engine.arrival_rates[RoadId.EAST] > engine.arrival_rates[RoadId.NORTH]

    engine.apply_preset(SimulationPresetId.HEAVY_SOUTH)
    assert engine.arrival_rates[RoadId.SOUTH] > engine.arrival_rates[RoadId.WEST]

    engine.apply_preset(SimulationPresetId.HEAVY_WEST)
    assert engine.arrival_rates[RoadId.WEST] > engine.arrival_rates[RoadId.SOUTH]

    engine.apply_preset(SimulationPresetId.LOW_TRAFFIC)
    assert all(rate < 0.2 for rate in engine.arrival_rates.values())

    with pytest.raises(ValueError):
        engine.set_arrival_rates({RoadId.NORTH: 5.0})
