"""Pure four-way traffic simulation engine for TRAFFICMIND AI.

Safety boundary:
This module models vehicle arrivals, queues, waiting times, and departures as
a read-only observer of signal lamp states. It MUST NEVER operate or import
physical traffic light hardware controllers.
"""

from collections import deque
from dataclasses import dataclass, field
import math
import random
from typing import Literal

from app.schemas.traffic import (
    RoadId,
    RoadMetrics,
    SimulationPresetId,
    SimulationPresetInfo,
    VehicleCounts,
)

VehicleType = Literal["car", "motorcycle", "bus", "truck"]
LampColor = Literal["green", "yellow", "red"]

MAX_ROAD_CAPACITY = 24
GREEN_DISCHARGE_UNITS_PER_SECOND = 2

VEHICLE_TYPES: tuple[VehicleType, ...] = ("car", "motorcycle", "bus", "truck")
VEHICLE_WEIGHTS: tuple[float, ...] = (0.62, 0.22, 0.08, 0.08)
VEHICLE_LENGTH_METERS: dict[VehicleType, float] = {
    "car": 4.5,
    "motorcycle": 2.2,
    "bus": 10.5,
    "truck": 9.0,
}
VEHICLE_SERVICE_UNITS: dict[VehicleType, int] = {
    "car": 1,
    "motorcycle": 1,
    "bus": 2,
    "truck": 2,
}


@dataclass(frozen=True)
class PresetDefinition:
    """Immutable definition of a demonstration traffic preset."""

    preset_id: SimulationPresetId
    label: str
    description: str
    arrival_rates: dict[RoadId, float]
    initial_queues: dict[RoadId, int]


SIMULATION_PRESETS: dict[SimulationPresetId, PresetDefinition] = {
    SimulationPresetId.BALANCED: PresetDefinition(
        preset_id=SimulationPresetId.BALANCED,
        label="Balanced Traffic",
        description="Steady, symmetric vehicle flow across all four approaches.",
        arrival_rates={
            RoadId.NORTH: 0.45,
            RoadId.EAST: 0.45,
            RoadId.SOUTH: 0.45,
            RoadId.WEST: 0.45,
        },
        initial_queues={
            RoadId.NORTH: 4,
            RoadId.EAST: 4,
            RoadId.SOUTH: 4,
            RoadId.WEST: 4,
        },
    ),
    SimulationPresetId.HEAVY_NORTH: PresetDefinition(
        preset_id=SimulationPresetId.HEAVY_NORTH,
        label="Heavy North Traffic",
        description="High inbound demand concentrated on the North approach.",
        arrival_rates={
            RoadId.NORTH: 1.25,
            RoadId.EAST: 0.25,
            RoadId.SOUTH: 0.35,
            RoadId.WEST: 0.25,
        },
        initial_queues={
            RoadId.NORTH: 11,
            RoadId.EAST: 3,
            RoadId.SOUTH: 4,
            RoadId.WEST: 3,
        },
    ),
    SimulationPresetId.HEAVY_EAST: PresetDefinition(
        preset_id=SimulationPresetId.HEAVY_EAST,
        label="Heavy East Traffic",
        description="High inbound demand concentrated on the East approach.",
        arrival_rates={
            RoadId.NORTH: 0.25,
            RoadId.EAST: 1.25,
            RoadId.SOUTH: 0.25,
            RoadId.WEST: 0.35,
        },
        initial_queues={
            RoadId.NORTH: 3,
            RoadId.EAST: 11,
            RoadId.SOUTH: 3,
            RoadId.WEST: 4,
        },
    ),
    SimulationPresetId.HEAVY_SOUTH: PresetDefinition(
        preset_id=SimulationPresetId.HEAVY_SOUTH,
        label="Heavy South Traffic",
        description="High inbound demand concentrated on the South approach.",
        arrival_rates={
            RoadId.NORTH: 0.35,
            RoadId.EAST: 0.25,
            RoadId.SOUTH: 1.25,
            RoadId.WEST: 0.25,
        },
        initial_queues={
            RoadId.NORTH: 4,
            RoadId.EAST: 3,
            RoadId.SOUTH: 11,
            RoadId.WEST: 3,
        },
    ),
    SimulationPresetId.HEAVY_WEST: PresetDefinition(
        preset_id=SimulationPresetId.HEAVY_WEST,
        label="Heavy West Traffic",
        description="High inbound demand concentrated on the West approach.",
        arrival_rates={
            RoadId.NORTH: 0.25,
            RoadId.EAST: 0.35,
            RoadId.SOUTH: 0.25,
            RoadId.WEST: 1.25,
        },
        initial_queues={
            RoadId.NORTH: 3,
            RoadId.EAST: 4,
            RoadId.SOUTH: 3,
            RoadId.WEST: 11,
        },
    ),
    SimulationPresetId.SUDDEN_CONGESTION: PresetDefinition(
        preset_id=SimulationPresetId.SUDDEN_CONGESTION,
        label="Sudden Congestion",
        description="Simultaneous multi-approach traffic surge simulating rush-hour shock.",
        arrival_rates={
            RoadId.NORTH: 1.45,
            RoadId.EAST: 1.30,
            RoadId.SOUTH: 1.35,
            RoadId.WEST: 1.20,
        },
        initial_queues={
            RoadId.NORTH: 14,
            RoadId.EAST: 13,
            RoadId.SOUTH: 13,
            RoadId.WEST: 12,
        },
    ),
    SimulationPresetId.LOW_TRAFFIC: PresetDefinition(
        preset_id=SimulationPresetId.LOW_TRAFFIC,
        label="Low Traffic",
        description="Light off-peak vehicle arrivals across all approaches.",
        arrival_rates={
            RoadId.NORTH: 0.12,
            RoadId.EAST: 0.12,
            RoadId.SOUTH: 0.12,
            RoadId.WEST: 0.12,
        },
        initial_queues={
            RoadId.NORTH: 2,
            RoadId.EAST: 1,
            RoadId.SOUTH: 2,
            RoadId.WEST: 1,
        },
    ),
}


@dataclass
class SimulatedVehicle:
    """Single simulated vehicle waiting in an approach lane queue."""

    vehicle_type: VehicleType
    wait_seconds: float = 0.0


@dataclass
class RoadQueueState:
    """Mutable queue and throughput counters for one simulated approach."""

    arrival_rate: float
    queue: deque[SimulatedVehicle] = field(default_factory=deque)
    last_arriving: int = 0
    last_served: int = 0
    total_arrived: int = 0
    total_served: int = 0


class TrafficSimulationEngine:
    """Deterministic, seeded four-way traffic queue and arrival simulator."""

    def __init__(
        self,
        *,
        seed: int = 42,
        preset_id: SimulationPresetId = SimulationPresetId.BALANCED,
    ) -> None:
        self._seed = seed
        self._rng = random.Random(seed)
        self._active_preset = preset_id
        self._roads: dict[RoadId, RoadQueueState] = {}
        self.apply_preset(preset_id, seed=seed)

    @property
    def seed(self) -> int:
        """Return the RNG seed used by this engine instance."""
        return self._seed

    @property
    def active_preset(self) -> SimulationPresetId:
        """Return the active demonstration preset identifier."""
        return self._active_preset

    @property
    def arrival_rates(self) -> dict[RoadId, float]:
        """Return current per-road arrival rates (vehicles/second)."""
        return {road: state.arrival_rate for road, state in self._roads.items()}

    def list_presets(self) -> list[SimulationPresetInfo]:
        """Return metadata for all seven built-in demonstration presets."""
        return [
            SimulationPresetInfo(
                preset_id=preset.preset_id,
                label=preset.label,
                description=preset.description,
                arrival_rates=dict(preset.arrival_rates),
                is_simulated=True,
            )
            for preset in SIMULATION_PRESETS.values()
        ]

    def apply_preset(
        self,
        preset_id: SimulationPresetId,
        *,
        seed: int | None = None,
    ) -> None:
        """Reset queues and arrival rates to match the chosen preset."""
        if seed is not None:
            self._seed = seed
            self._rng = random.Random(seed)

        preset = SIMULATION_PRESETS[preset_id]
        self._active_preset = preset_id
        self._roads = {}

        for road in (RoadId.NORTH, RoadId.EAST, RoadId.SOUTH, RoadId.WEST):
            initial_count = preset.initial_queues[road]
            queue: deque[SimulatedVehicle] = deque()
            for idx in range(initial_count):
                vtype = self._sample_vehicle_type()
                # Stagger initial waiting time slightly so pre-seeded queues look realistic
                queue.append(
                    SimulatedVehicle(
                        vehicle_type=vtype,
                        wait_seconds=float((initial_count - idx) * 1.5),
                    )
                )
            self._roads[road] = RoadQueueState(
                arrival_rate=preset.arrival_rates[road],
                queue=queue,
                last_arriving=initial_count,
                last_served=0,
                total_arrived=initial_count,
                total_served=0,
            )

    def set_arrival_rates(
        self,
        rates: dict[RoadId, float],
        *,
        seed: int | None = None,
    ) -> None:
        """Update configurable arrival rates for one or more roads."""
        if seed is not None:
            self._seed = seed
            self._rng = random.Random(seed)

        for road, rate in rates.items():
            if not 0.0 <= rate <= 3.0:
                raise ValueError(
                    f"Arrival rate for {road.value} must be between 0.0 and 3.0."
                )
            self._roads[road].arrival_rate = round(rate, 2)

    def step(
        self,
        road_states: dict[RoadId, LampColor],
        *,
        dt_seconds: float = 1.0,
        emergency_road: RoadId | None = None,
    ) -> dict[RoadId, RoadMetrics]:
        """Advance traffic simulation by dt_seconds observing (never controlling) signal lamps."""
        for road in (RoadId.NORTH, RoadId.EAST, RoadId.SOUTH, RoadId.WEST):
            state = self._roads[road]
            lamp = road_states[road]

            # 1. Sample arrivals for this tick using seeded Poisson draw
            arriving = self._sample_arrivals(state.arrival_rate * dt_seconds)
            available_space = max(0, MAX_ROAD_CAPACITY - len(state.queue))
            accepted_arrivals = min(arriving, available_space)

            for _ in range(accepted_arrivals):
                state.queue.append(SimulatedVehicle(vehicle_type=self._sample_vehicle_type()))

            state.last_arriving = accepted_arrivals
            state.total_arrived += accepted_arrivals

            # 2. Serve vehicles ONLY when signal lamp is green
            served = 0
            if lamp == "green" and state.queue:
                budget = max(1, int(round(GREEN_DISCHARGE_UNITS_PER_SECOND * dt_seconds)))
                while state.queue and budget > 0:
                    head = state.queue[0]
                    cost = VEHICLE_SERVICE_UNITS[head.vehicle_type]
                    if served > 0 and cost > budget:
                        break
                    state.queue.popleft()
                    served += 1
                    budget -= cost

            state.last_served = served
            state.total_served += served

            # 3. Increment waiting time for all vehicles still waiting in queue
            for vehicle in state.queue:
                vehicle.wait_seconds += dt_seconds

        return self.snapshot_metrics(emergency_road=emergency_road)

    def snapshot_metrics(
        self, *, emergency_road: RoadId | None = None
    ) -> dict[RoadId, RoadMetrics]:
        """Build typed RoadMetrics for all four approaches, clearly labeled as simulated."""
        metrics: dict[RoadId, RoadMetrics] = {}

        for road in (RoadId.NORTH, RoadId.EAST, RoadId.SOUTH, RoadId.WEST):
            state = self._roads[road]
            cars = 0
            motorcycles = 0
            buses = 0
            trucks = 0
            queue_meters = 0.0
            total_wait = 0.0
            max_wait = 0.0

            for vehicle in state.queue:
                if vehicle.vehicle_type == "car":
                    cars += 1
                elif vehicle.vehicle_type == "motorcycle":
                    motorcycles += 1
                elif vehicle.vehicle_type == "bus":
                    buses += 1
                else:
                    trucks += 1

                queue_meters += VEHICLE_LENGTH_METERS[vehicle.vehicle_type]
                total_wait += vehicle.wait_seconds
                if vehicle.wait_seconds > max_wait:
                    max_wait = vehicle.wait_seconds

            ambulances = 1 if emergency_road == road else 0
            counts = VehicleCounts(
                cars=cars,
                motorcycles=motorcycles,
                buses=buses,
                trucks=trucks,
                ambulances=ambulances,
            )

            queue_len = len(state.queue)
            avg_wait = total_wait / queue_len if queue_len > 0 else 0.0
            # Weighted occupancy relative to standard 20-car reference capacity (~90m)
            density = min(1.0, (queue_meters / 90.0))

            metrics[road] = RoadMetrics(
                road_id=road,
                vehicle_counts=counts,
                queue_length=queue_len,
                vehicles_arriving=state.last_arriving,
                vehicles_served=state.last_served,
                total_arrived=state.total_arrived,
                total_served=state.total_served,
                estimated_queue_meters=round(queue_meters, 1),
                waiting_time_seconds=round(total_wait, 1),
                avg_wait_seconds=round(avg_wait, 1),
                max_wait_seconds=round(max_wait, 1),
                arrival_rate=state.arrival_rate,
                density_score=round(density, 2),
                emergency_detected=ambulances > 0,
                is_simulated=True,
            )

        return metrics

    def _sample_vehicle_type(self) -> VehicleType:
        return self._rng.choices(VEHICLE_TYPES, weights=VEHICLE_WEIGHTS, k=1)[0]

    def _sample_arrivals(self, expected_mean: float) -> int:
        """Knuth Poisson sampler using instance RNG for reproducibility."""
        if expected_mean <= 0.0:
            return 0
        limit = math.exp(-expected_mean)
        k = 0
        product = 1.0
        while product > limit:
            k += 1
            product *= self._rng.random()
        return max(0, k - 1)
