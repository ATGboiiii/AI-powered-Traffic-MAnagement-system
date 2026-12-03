"""Core domain schemas for TRAFFICMIND AI."""

from enum import Enum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, computed_field, model_validator


class RoadId(str, Enum):
    """Supported four-way intersection approaches."""

    NORTH = "north"
    EAST = "east"
    SOUTH = "south"
    WEST = "west"


DensityCategory = Literal["LOW", "MEDIUM", "HIGH", "VERY HIGH"]
QualityState = Literal["fresh", "degraded", "stale", "unavailable"]


class NormalizedRoadScores(BaseModel):
    """Normalized [0.0, 1.0] road metrics kept strictly separate from raw counts."""

    model_config = ConfigDict(extra="forbid")

    queue_score_q: float = Field(
        default=0.0,
        ge=0.0,
        le=1.0,
        description="Normalized queue length score Q in [0.0, 1.0].",
    )
    waiting_score_w: float = Field(
        default=0.0,
        ge=0.0,
        le=1.0,
        description="Normalized waiting time score W in [0.0, 1.0].",
    )
    demand_score_d: float = Field(
        default=0.0,
        ge=0.0,
        le=1.0,
        description="Normalized arrival/volume demand score D in [0.0, 1.0].",
    )
    composite_density: float = Field(
        default=0.0,
        ge=0.0,
        le=1.0,
        description="Composite normalized density index in [0.0, 1.0].",
    )
    density_category: DensityCategory = Field(
        default="LOW",
        description="Discrete road density category (LOW, MEDIUM, HIGH, VERY HIGH).",
    )


class DataQualityStatus(BaseModel):
    """Freshness, availability, and anomaly diagnostics for a road's telemetry."""

    model_config = ConfigDict(extra="forbid")

    quality_status: QualityState = Field(
        default="fresh",
        description="Overall freshness and data quality classification.",
    )
    freshness_seconds: float | None = Field(
        default=0.0,
        ge=0.0,
        description="Age of latest observation in seconds (None if never observed).",
    )
    is_stale: bool = Field(
        default=False,
        description="True when observation age exceeds the configured staleness threshold.",
    )
    is_available: bool = Field(
        default=True,
        description="False when source data is missing or region is uncalibrated.",
    )
    anomalies_detected: list[str] = Field(
        default_factory=list,
        description="Sanitized anomalies encountered (e.g. negative, NaN, outlier, missing).",
    )
    reason: str | None = Field(
        default=None,
        description="Human-readable quality or unavailability note.",
    )


class RoadRollingSummary(BaseModel):
    """Rolling window statistics computed over recent ticks for one approach."""

    model_config = ConfigDict(extra="forbid")

    sample_count: int = Field(default=0, ge=0)
    rolling_avg_vehicles: float = Field(default=0.0, ge=0.0)
    rolling_avg_queue: float = Field(default=0.0, ge=0.0)
    rolling_avg_wait: float = Field(default=0.0, ge=0.0)


class SimulationPresetId(str, Enum):
    """Built-in demonstration traffic presets."""

    BALANCED = "balanced"
    HEAVY_NORTH = "heavy_north"
    HEAVY_EAST = "heavy_east"
    HEAVY_SOUTH = "heavy_south"
    HEAVY_WEST = "heavy_west"
    SUDDEN_CONGESTION = "sudden_congestion"
    LOW_TRAFFIC = "low_traffic"


class VehicleCounts(BaseModel):
    """Per-class vehicle counts observed or simulated on a single road."""

    model_config = ConfigDict(extra="forbid")

    cars: int = Field(default=0, ge=0, description="Number of passenger cars.")
    motorcycles: int = Field(default=0, ge=0, description="Number of motorcycles.")
    buses: int = Field(default=0, ge=0, description="Number of buses.")
    trucks: int = Field(default=0, ge=0, description="Number of trucks.")
    ambulances: int = Field(default=0, ge=0, description="Number of emergency ambulances.")

    @computed_field  # type: ignore[prop-decorator]
    @property
    def total(self) -> int:
        """Total vehicle count across all classes."""
        return (
            self.cars
            + self.motorcycles
            + self.buses
            + self.trucks
            + self.ambulances
        )


class RoadMetrics(BaseModel):
    """Aggregated traffic state for one approach road."""

    model_config = ConfigDict(extra="forbid")

    road_id: RoadId = Field(description="Intersection road identifier.")
    vehicle_counts: VehicleCounts = Field(
        default_factory=VehicleCounts,
        description="Classified vehicle counts for this approach.",
    )
    queue_length: int = Field(
        default=0,
        ge=0,
        description="Estimated number of queued vehicles waiting at the stop line.",
    )
    vehicles_arriving: int = Field(
        default=0,
        ge=0,
        description="Vehicles arriving on this approach during the current tick.",
    )
    vehicles_served: int = Field(
        default=0,
        ge=0,
        description="Vehicles departing/served on this approach during the current tick.",
    )
    total_arrived: int = Field(
        default=0,
        ge=0,
        description="Cumulative vehicles that have arrived on this approach.",
    )
    total_served: int = Field(
        default=0,
        ge=0,
        description="Cumulative vehicles served on this approach.",
    )
    estimated_queue_meters: float = Field(
        default=0.0,
        ge=0.0,
        description="Estimated physical queue length in scaled miniature units (meters equiv).",
    )
    waiting_time_seconds: float = Field(
        default=0.0,
        ge=0.0,
        description="Sum of waiting durations across currently queued vehicles (seconds).",
    )
    avg_wait_seconds: float = Field(
        default=0.0,
        ge=0.0,
        description="Average waiting duration for queued vehicles in seconds.",
    )
    max_wait_seconds: float = Field(
        default=0.0,
        ge=0.0,
        description="Maximum waiting duration among queued vehicles in seconds.",
    )
    arrival_rate: float = Field(
        default=0.45,
        ge=0.0,
        le=3.0,
        description="Configured vehicle arrival rate (vehicles/second).",
    )
    density_score: float = Field(
        default=0.0,
        ge=0.0,
        le=1.0,
        description="Normalized road occupancy score in [0.0, 1.0].",
    )
    emergency_detected: bool = Field(
        default=False,
        description="Whether an emergency vehicle is active on this approach.",
    )
    is_simulated: bool = Field(
        default=True,
        description="Explicit label indicating whether these metrics are simulated.",
    )
    normalized: NormalizedRoadScores = Field(
        default_factory=NormalizedRoadScores,
        description="Normalized 0-1 scores (Q, W, D) kept separate from raw counts.",
    )
    data_quality: DataQualityStatus = Field(
        default_factory=DataQualityStatus,
        description="Freshness and quality diagnostics for this approach.",
    )
    rolling_summary: RoadRollingSummary = Field(
        default_factory=RoadRollingSummary,
        description="Rolling window summary statistics for this approach.",
    )


class CongestionPrediction(BaseModel):
    """Short-horizon congestion prediction (30–60s) for a single road."""

    model_config = ConfigDict(extra="forbid")

    road_id: RoadId = Field(description="Target road identifier.")
    horizon_seconds: int = Field(
        default=45,
        ge=30,
        le=60,
        description="Forecast horizon in seconds (30–60s).",
    )
    predicted_level: Literal["low", "moderate", "high", "severe"] = Field(
        description="Predicted congestion category."
    )
    congestion_score: float = Field(
        ge=0.0,
        le=1.0,
        description="Normalized predicted congestion score in [0.0, 1.0].",
    )
    confidence: float = Field(
        ge=0.0,
        le=1.0,
        description="Model or heuristic confidence score in [0.0, 1.0].",
    )
    source: Literal["ml_model", "simulation_heuristic", "fallback"] = Field(
        default="simulation_heuristic",
        description="Origin of the prediction.",
    )


class SignalPhase(BaseModel):
    """Current signal phase state across all four approaches."""

    model_config = ConfigDict(extra="forbid")

    phase_id: str = Field(description="Current phase identifier (e.g. NS_AXIS, EW_AXIS).")
    state: Literal["green", "yellow", "all_red"] = Field(
        description="Current signal transition state."
    )
    active_green_roads: list[RoadId] = Field(
        default_factory=list,
        description="Roads currently holding GREEN (empty during all_red).",
    )
    road_states: dict[RoadId, Literal["green", "yellow", "red"]] = Field(
        description="Per-road lamp color state."
    )
    remaining_seconds: int = Field(
        ge=0,
        description="Seconds remaining in the current state.",
    )
    duration_seconds: int = Field(
        ge=1,
        description="Total allocated duration for the current state.",
    )
    is_emergency_override: bool = Field(
        default=False,
        description="Whether the current phase is serving an emergency override.",
    )
    cycle_number: int = Field(
        default=1,
        ge=1,
        description="Monotonic intersection cycle counter.",
    )

    @model_validator(mode="after")
    def validate_signal_invariants(self) -> "SignalPhase":
        """Ensure all four roads are represented and conflicting axes are never both green."""
        expected_roads = {RoadId.NORTH, RoadId.EAST, RoadId.SOUTH, RoadId.WEST}
        if set(self.road_states.keys()) != expected_roads:
            raise ValueError("road_states must define states for north, east, south, and west.")

        ns_green = (
            self.road_states[RoadId.NORTH] == "green"
            or self.road_states[RoadId.SOUTH] == "green"
        )
        ew_green = (
            self.road_states[RoadId.EAST] == "green"
            or self.road_states[RoadId.WEST] == "green"
        )
        if ns_green and ew_green:
            raise ValueError("Conflicting axes (NS and EW) cannot be green simultaneously.")

        if self.state == "all_red" and any(
            lamp != "red" for lamp in self.road_states.values()
        ):
            raise ValueError("All roads must be red during all_red state.")

        return self


class EmergencyEvent(BaseModel):
    """Active or cleared emergency priority event."""

    model_config = ConfigDict(extra="forbid")

    event_id: str = Field(description="Unique event identifier.")
    active: bool = Field(description="Whether emergency priority is currently active.")
    road_id: RoadId | None = Field(
        default=None,
        description="Priority approach road when active.",
    )
    source: Literal["manual", "camera", "simulation", "none"] = Field(
        default="none",
        description="Origin of the emergency trigger.",
    )
    triggered_at_utc: str | None = Field(
        default=None,
        description="UTC ISO-8601 timestamp when triggered.",
    )
    cleared_at_utc: str | None = Field(
        default=None,
        description="UTC ISO-8601 timestamp when cleared.",
    )
    reason: str = Field(
        default="No active emergency.",
        description="Human-readable event description.",
    )
    announcement_text: str | None = Field(
        default=None,
        description="Voice announcement prompt for emergency alerts.",
    )


class SystemHealth(BaseModel):
    """Overall subsystem health and readiness status."""

    model_config = ConfigDict(extra="forbid")

    status: Literal["ok", "degraded"] = Field(
        description="Overall backend readiness state."
    )
    service: str = Field(description="Service display name.")
    version: str = Field(description="Application semantic version.")
    environment: str = Field(description="Current runtime environment.")
    mode: Literal["simulation", "camera", "hybrid"] = Field(
        description="Configured traffic input mode."
    )
    simulation_running: bool = Field(
        default=False,
        description="Whether background simulation broadcasting is active.",
    )
    simulation_available: bool = Field(
        default=True,
        description="Whether fallback simulation mode is enabled.",
    )
    camera_status: Literal["standby", "connected", "unavailable"] = Field(
        default="standby",
        description="Camera / CV source status.",
    )
    ml_model_status: Literal["standby", "loaded", "fallback"] = Field(
        default="standby",
        description="ML prediction subsystem status.",
    )
    hardware_status: Literal["disconnected", "connected", "mock"] = Field(
        default="mock",
        description="Optional ESP32/Arduino hardware link status.",
    )
    warnings: list[str] = Field(
        default_factory=list,
        description="Active non-fatal subsystem warnings.",
    )
    safety_notice: str = Field(
        description="Educational miniature safety reminder."
    )
    timestamp_utc: str = Field(description="UTC ISO-8601 timestamp.")


class DecisionExplanation(BaseModel):
    """Human-readable explanation for the current signal allocation decision."""

    model_config = ConfigDict(extra="forbid")

    decision_id: str = Field(description="Unique decision identifier.")
    timestamp_utc: str = Field(description="UTC ISO-8601 timestamp.")
    selected_roads: list[RoadId] = Field(
        default_factory=list,
        description="Roads selected for green service.",
    )
    allocated_green_seconds: int = Field(
        ge=0,
        description="Green duration allocated in seconds.",
    )
    fairness_applied: bool = Field(
        default=False,
        description="Whether a fairness/starvation rule influenced this choice.",
    )
    emergency_override: bool = Field(
        default=False,
        description="Whether an emergency override dictated this decision.",
    )
    summary: str = Field(description="Concise summary of why this decision was made.")
    reasons: list[str] = Field(
        default_factory=list,
        description="Supporting reasoning bullets shown in the dashboard.",
    )
    factor_contributions: dict[str, int] = Field(
        default_factory=dict,
        description="Percentage weights (queue, waiting_time, demand, forecast) from DecisionEngine.",
    )


class DashboardSnapshot(BaseModel):
    """Complete live intersection payload sent via REST and /ws/live."""

    model_config = ConfigDict(extra="forbid")

    snapshot_id: str = Field(description="Unique snapshot identifier.")
    timestamp_utc: str = Field(description="UTC ISO-8601 timestamp.")
    tick: int = Field(ge=0, description="Simulation tick counter.")
    simulation_running: bool = Field(
        description="Whether continuous simulation loop is running."
    )
    is_simulated: bool = Field(
        default=True,
        description="Explicit flag indicating telemetry comes from the simulator.",
    )
    data_source: Literal["simulation", "camera", "hybrid"] = Field(
        default="simulation",
        description="Origin of the traffic telemetry.",
    )
    active_preset: SimulationPresetId = Field(
        default=SimulationPresetId.BALANCED,
        description="Currently active simulation preset.",
    )
    total_vehicles_served: int = Field(
        default=0,
        ge=0,
        description="Total vehicles served across all four approaches.",
    )
    intersection_avg_wait_seconds: float = Field(
        default=0.0,
        ge=0.0,
        description="Average queued waiting time across all four approaches.",
    )
    intersection_max_wait_seconds: float = Field(
        default=0.0,
        ge=0.0,
        description="Maximum queued waiting time observed across all approaches.",
    )
    roads: dict[RoadId, RoadMetrics] = Field(
        description="Metrics keyed by all four road IDs."
    )
    signal_phase: SignalPhase = Field(description="Current signal phase state.")
    predictions: dict[RoadId, CongestionPrediction] = Field(
        description="Short-horizon congestion forecasts keyed by road ID."
    )
    emergency: EmergencyEvent = Field(description="Current emergency status.")
    decision_explanation: DecisionExplanation = Field(
        description="Current AI explanation payload."
    )
    system_health: SystemHealth = Field(description="Current subsystem health.")

    @model_validator(mode="after")
    def validate_all_four_roads(self) -> "DashboardSnapshot":
        """Ensure roads and predictions contain all four approaches."""
        expected = {RoadId.NORTH, RoadId.EAST, RoadId.SOUTH, RoadId.WEST}
        if set(self.roads.keys()) != expected:
            raise ValueError("roads must contain north, east, south, and west.")
        if set(self.predictions.keys()) != expected:
            raise ValueError("predictions must contain north, east, south, and west.")
        return self


class SimulationControlResponse(BaseModel):
    """Response returned by simulation start/stop endpoints."""

    model_config = ConfigDict(extra="forbid")

    status: Literal["started", "already_running", "stopped", "already_stopped"]
    simulation_running: bool
    tick: int = Field(ge=0)
    message: str
    snapshot: DashboardSnapshot


class ManualEmergencyRequest(BaseModel):
    """Request body for triggering or clearing a manual emergency override."""

    model_config = ConfigDict(extra="forbid")

    road_id: RoadId = Field(description="Approach where the emergency vehicle is located.")
    active: bool = Field(
        default=True,
        description="True to trigger emergency priority; False to clear it.",
    )
    reason: str = Field(
        default="Manual ambulance priority trigger",
        min_length=3,
        max_length=200,
        description="Human-readable reason for the emergency trigger.",
    )


class ManualEmergencyResponse(BaseModel):
    """Response returned by POST /api/emergency/manual."""

    model_config = ConfigDict(extra="forbid")

    status: Literal["emergency_activated", "emergency_cleared"]
    emergency: EmergencyEvent
    snapshot: DashboardSnapshot


class ErrorResponse(BaseModel):
    """Standardized API error payload."""

    model_config = ConfigDict(extra="forbid")

    error: str
    detail: str | list[dict[str, object]]
    timestamp_utc: str


class SimulationPresetInfo(BaseModel):
    """Metadata and arrival rates for a demonstration traffic preset."""

    model_config = ConfigDict(extra="forbid")

    preset_id: SimulationPresetId
    label: str
    description: str
    arrival_rates: dict[RoadId, float]
    is_simulated: bool = True


class SimulationConfigUpdate(BaseModel):
    """Request body for switching preset or updating per-road arrival rates."""

    model_config = ConfigDict(extra="forbid")

    preset_id: SimulationPresetId | None = Field(
        default=None,
        description="Optional demonstration preset to apply.",
    )
    arrival_rates: dict[RoadId, float] | None = Field(
        default=None,
        description="Optional per-road arrival rates in vehicles/second [0.0, 3.0].",
    )
    seed: int | None = Field(
        default=None,
        ge=0,
        description="Optional reproducible random seed to reset simulator RNG.",
    )

    @model_validator(mode="after")
    def validate_payload(self) -> "SimulationConfigUpdate":
        """Ensure at least one field is provided and arrival rates stay within bounds."""
        if self.preset_id is None and self.arrival_rates is None and self.seed is None:
            raise ValueError(
                "Provide at least one of preset_id, arrival_rates, or seed."
            )
        if self.arrival_rates is not None:
            for road, rate in self.arrival_rates.items():
                if not 0.0 <= rate <= 3.0:
                    raise ValueError(
                        f"Arrival rate for {road.value} must be between 0.0 and 3.0 veh/s."
                    )
        return self


class SimulationConfigResponse(BaseModel):
    """Current simulator configuration, presets, and latest simulated snapshot."""

    model_config = ConfigDict(extra="forbid")

    status: Literal["ok", "updated"]
    active_preset: SimulationPresetId
    arrival_rates: dict[RoadId, float]
    seed: int = Field(ge=0)
    is_simulated: bool = True
    presets: list[SimulationPresetInfo]
    snapshot: DashboardSnapshot


class RoadMetricHistoryEntry(BaseModel):
    """Single rolling history record for one road approach."""

    model_config = ConfigDict(extra="forbid")

    timestamp_utc: str
    vehicle_count: int = Field(ge=0)
    queue_length: int = Field(ge=0)
    arrival_rate: float = Field(ge=0.0)
    avg_wait_seconds: float = Field(ge=0.0)
    queue_score_q: float = Field(ge=0.0, le=1.0)
    waiting_score_w: float = Field(ge=0.0, le=1.0)
    demand_score_d: float = Field(ge=0.0, le=1.0)
    density_category: DensityCategory
    quality_status: QualityState


class MetricsHistoryResponse(BaseModel):
    """Rolling per-road metric history exposed via GET /api/metrics/history."""

    model_config = ConfigDict(extra="forbid")

    window_size: int = Field(ge=1)
    history: dict[RoadId, list[RoadMetricHistoryEntry]]
