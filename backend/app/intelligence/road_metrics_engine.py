"""Road Metrics Engine for TRAFFICMIND AI.

Transforms raw simulator or computer-vision road observations into:
- Validated raw metrics (vehicle count, queue length, arrival rate, waiting time)
- Strictly separated [0.0, 1.0] normalized scores (Q, W, D, composite_density)
- Discrete density categories (LOW, MEDIUM, HIGH, VERY HIGH)
- Data freshness & quality diagnostics (missing, stale, negative/NaN/outlier handling)
- Per-road rolling metric history
"""

from collections import deque
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timezone
import math
import time
from typing import Mapping

from app.schemas.traffic import (
    DataQualityStatus,
    DensityCategory,
    MetricsHistoryResponse,
    NormalizedRoadScores,
    QualityState,
    RoadId,
    RoadMetricHistoryEntry,
    RoadMetrics,
    RoadRollingSummary,
    VehicleCounts,
)

# Documented reference bounds for 0-1 normalization
MAX_QUEUE_REF = 20.0
MAX_WAIT_REF_SECONDS = 60.0
MAX_VEHICLE_COUNT_REF = 24.0
MAX_ARRIVAL_RATE_REF = 1.5

# Outlier safety caps prior to normalization
OUTLIER_MAX_VEHICLES = 120.0
OUTLIER_MAX_QUEUE = 120.0
OUTLIER_MAX_WAIT_SECONDS = 600.0
OUTLIER_MAX_ARRIVAL_RATE = 3.0


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _clamp(value: float, low: float = 0.0, high: float = 1.0) -> float:
    return max(low, min(high, value))


def classify_density(score: float) -> DensityCategory:
    """Classify a normalized [0.0, 1.0] density score into LOW/MEDIUM/HIGH/VERY HIGH."""
    clamped = _clamp(score, 0.0, 1.0)
    if clamped < 0.25:
        return "LOW"
    if clamped < 0.55:
        return "MEDIUM"
    if clamped < 0.80:
        return "HIGH"
    return "VERY HIGH"


def compute_normalized_scores(
    *,
    vehicle_count: int,
    queue_length: int,
    avg_wait_seconds: float,
    arrival_rate: float,
) -> NormalizedRoadScores:
    """Compute documented [0.0, 1.0] normalized Q, W, D scores and density category."""
    q = round(_clamp(queue_length / MAX_QUEUE_REF), 3)
    w = round(_clamp(avg_wait_seconds / MAX_WAIT_REF_SECONDS), 3)
    d = round(
        _clamp(
            0.55 * (vehicle_count / MAX_VEHICLE_COUNT_REF)
            + 0.45 * (arrival_rate / MAX_ARRIVAL_RATE_REF)
        ),
        3,
    )
    composite = round(_clamp(0.50 * q + 0.30 * d + 0.20 * w), 3)
    category = classify_density(composite)

    return NormalizedRoadScores(
        queue_score_q=q,
        waiting_score_w=w,
        demand_score_d=d,
        composite_density=composite,
        density_category=category,
    )


@dataclass
class RawRoadObservation:
    """Unvalidated raw input observation for a single road approach."""

    vehicle_count: float | int | None = None
    vehicle_counts: VehicleCounts | None = None
    queue_length: float | int | None = None
    arrival_rate: float | int | None = None
    waiting_time_seconds: float | int | None = None
    avg_wait_seconds: float | int | None = None
    max_wait_seconds: float | int | None = None
    estimated_queue_meters: float | int | None = None
    vehicles_arriving: int = 0
    vehicles_served: int = 0
    total_arrived: int = 0
    total_served: int = 0
    emergency_detected: bool = False
    is_simulated: bool = True
    is_available: bool = True
    observed_at_monotonic: float | None = None
    unavailable_reason: str | None = None


class RoadMetricsEngine:
    """Normalizes, validates, classifies, and records rolling history for 4 roads."""

    def __init__(
        self,
        *,
        history_size: int = 30,
        stale_threshold_seconds: float = 5.0,
        clock: Callable[[], float] | None = None,
    ) -> None:
        self._history_size = max(1, history_size)
        self._stale_threshold_seconds = max(0.5, stale_threshold_seconds)
        self._clock = clock or time.monotonic
        self._history: dict[RoadId, deque[RoadMetricHistoryEntry]] = {
            road: deque(maxlen=self._history_size)
            for road in (RoadId.NORTH, RoadId.EAST, RoadId.SOUTH, RoadId.WEST)
        }

    def reset_history(self) -> None:
        """Clear rolling history buffers for all four approaches."""
        for road in (RoadId.NORTH, RoadId.EAST, RoadId.SOUTH, RoadId.WEST):
            self._history[road].clear()

    def get_history(self) -> MetricsHistoryResponse:
        """Return rolling history entries for all four approaches."""
        return MetricsHistoryResponse(
            window_size=self._history_size,
            history={
                road: list(self._history[road])
                for road in (RoadId.NORTH, RoadId.EAST, RoadId.SOUTH, RoadId.WEST)
            },
        )

    def process_metrics_map(
        self,
        roads: Mapping[RoadId, RoadMetrics] | None,
        *,
        observed_at_monotonic: float | None = None,
        record_history: bool = True,
    ) -> dict[RoadId, RoadMetrics]:
        """Convert existing simulator RoadMetrics into normalized/validated RoadMetrics."""
        observations: dict[RoadId, RawRoadObservation] = {}
        if roads is not None:
            for road_id, rm in roads.items():
                observations[road_id] = RawRoadObservation(
                    vehicle_count=rm.vehicle_counts.total,
                    vehicle_counts=rm.vehicle_counts,
                    queue_length=rm.queue_length,
                    arrival_rate=rm.arrival_rate,
                    waiting_time_seconds=rm.waiting_time_seconds,
                    avg_wait_seconds=rm.avg_wait_seconds,
                    max_wait_seconds=rm.max_wait_seconds,
                    estimated_queue_meters=rm.estimated_queue_meters,
                    vehicles_arriving=rm.vehicles_arriving,
                    vehicles_served=rm.vehicles_served,
                    total_arrived=rm.total_arrived,
                    total_served=rm.total_served,
                    emergency_detected=rm.emergency_detected,
                    is_simulated=rm.is_simulated,
                    is_available=True,
                    observed_at_monotonic=observed_at_monotonic,
                )
        return self.process_observations(observations, record_history=record_history)

    def process_observations(
        self,
        observations: Mapping[RoadId, RawRoadObservation | None] | None,
        *,
        record_history: bool = True,
    ) -> dict[RoadId, RoadMetrics]:
        """Validate, sanitize, normalize, classify, and store metrics for all 4 roads."""
        now_mono = self._clock()
        now_utc = _utc_now()
        results: dict[RoadId, RoadMetrics] = {}

        for road in (RoadId.NORTH, RoadId.EAST, RoadId.SOUTH, RoadId.WEST):
            obs = observations.get(road) if observations is not None else None
            results[road] = self._process_single_road(
                road,
                obs,
                now_mono=now_mono,
                now_utc=now_utc,
                record_history=record_history,
            )

        return results

    def _process_single_road(
        self,
        road: RoadId,
        obs: RawRoadObservation | None,
        *,
        now_mono: float,
        now_utc: str,
        record_history: bool,
    ) -> RoadMetrics:
        anomalies: list[str] = []

        # 1. Handle missing or explicitly unavailable road data
        if obs is None:
            anomalies.append("missing_road_data")
            quality = DataQualityStatus(
                quality_status="unavailable",
                freshness_seconds=None,
                is_stale=False,
                is_available=False,
                anomalies_detected=anomalies,
                reason="No observation provided for this road.",
            )
            return RoadMetrics(
                road_id=road,
                normalized=NormalizedRoadScores(),
                data_quality=quality,
                rolling_summary=self._build_rolling_summary(road),
            )

        if not obs.is_available:
            anomalies.append(obs.unavailable_reason or "source_unavailable")
            quality = DataQualityStatus(
                quality_status="unavailable",
                freshness_seconds=None,
                is_stale=obs.unavailable_reason == "stale_feed",
                is_available=False,
                anomalies_detected=anomalies,
                reason=obs.unavailable_reason or "Road metrics marked unavailable.",
            )
            return RoadMetrics(
                road_id=road,
                is_simulated=obs.is_simulated,
                normalized=NormalizedRoadScores(),
                data_quality=quality,
                rolling_summary=self._build_rolling_summary(road),
            )

        # 2. Check freshness / stale frame status
        freshness: float | None = 0.0
        is_stale = False
        if obs.observed_at_monotonic is not None:
            freshness = round(max(0.0, now_mono - obs.observed_at_monotonic), 2)
            if freshness > self._stale_threshold_seconds:
                is_stale = True
                anomalies.append("stale_frame")

        # 3. Sanitize raw numerical values (missing, NaN/Inf, negative, extreme outliers)
        raw_total_in = (
            obs.vehicle_count
            if obs.vehicle_count is not None
            else (obs.vehicle_counts.total if obs.vehicle_counts is not None else None)
        )
        v_count_f, v_anoms = self._sanitize_number(
            raw_total_in, name="vehicle_count", max_cap=OUTLIER_MAX_VEHICLES
        )
        anomalies.extend(v_anoms)

        queue_f, q_anoms = self._sanitize_number(
            obs.queue_length if obs.queue_length is not None else v_count_f,
            name="queue_length",
            max_cap=OUTLIER_MAX_QUEUE,
        )
        anomalies.extend(q_anoms)

        arrival_f, r_anoms = self._sanitize_number(
            obs.arrival_rate if obs.arrival_rate is not None else 0.0,
            name="arrival_rate",
            max_cap=OUTLIER_MAX_ARRIVAL_RATE,
        )
        anomalies.extend(r_anoms)

        avg_wait_f, w_anoms = self._sanitize_number(
            obs.avg_wait_seconds if obs.avg_wait_seconds is not None else 0.0,
            name="avg_wait_seconds",
            max_cap=OUTLIER_MAX_WAIT_SECONDS,
        )
        anomalies.extend(w_anoms)

        max_wait_f, mw_anoms = self._sanitize_number(
            obs.max_wait_seconds if obs.max_wait_seconds is not None else avg_wait_f,
            name="max_wait_seconds",
            max_cap=OUTLIER_MAX_WAIT_SECONDS,
        )
        anomalies.extend(mw_anoms)
        max_wait_f = max(max_wait_f, avg_wait_f)

        total_wait_f, tw_anoms = self._sanitize_number(
            obs.waiting_time_seconds
            if obs.waiting_time_seconds is not None
            else avg_wait_f * queue_f,
            name="waiting_time_seconds",
            max_cap=OUTLIER_MAX_WAIT_SECONDS * OUTLIER_MAX_QUEUE,
        )
        anomalies.extend(tw_anoms)

        vehicle_count = int(round(v_count_f))
        queue_length = int(round(queue_f))

        # Preserve classified counts if provided; otherwise represent sanitized total as cars
        if obs.vehicle_counts is not None:
            counts = obs.vehicle_counts
        else:
            counts = VehicleCounts(
                cars=vehicle_count,
                ambulances=1 if obs.emergency_detected else 0,
            )

        queue_meters = (
            round(max(0.0, float(obs.estimated_queue_meters)), 1)
            if obs.estimated_queue_meters is not None
            and math.isfinite(float(obs.estimated_queue_meters))
            else round(queue_length * 4.5, 1)
        )

        # 4. Compute separate normalized scores (Q, W, D) and density category
        normalized = compute_normalized_scores(
            vehicle_count=vehicle_count,
            queue_length=queue_length,
            avg_wait_seconds=avg_wait_f,
            arrival_rate=arrival_f,
        )

        # 5. Determine overall quality status
        deduped_anomalies = list(dict.fromkeys(anomalies))
        quality_status: QualityState
        reason: str | None = None
        if is_stale:
            quality_status = "stale"
            reason = (
                f"Observation age ({freshness}s) exceeded "
                f"{self._stale_threshold_seconds}s threshold."
            )
        elif deduped_anomalies:
            quality_status = "degraded"
            reason = f"Sanitized input anomalies: {', '.join(deduped_anomalies)}."
        else:
            quality_status = "fresh"

        quality = DataQualityStatus(
            quality_status=quality_status,
            freshness_seconds=freshness,
            is_stale=is_stale,
            is_available=True,
            anomalies_detected=deduped_anomalies,
            reason=reason,
        )

        if record_history:
            self._history[road].append(
                RoadMetricHistoryEntry(
                    timestamp_utc=now_utc,
                    vehicle_count=vehicle_count,
                    queue_length=queue_length,
                    arrival_rate=round(arrival_f, 2),
                    avg_wait_seconds=round(avg_wait_f, 1),
                    queue_score_q=normalized.queue_score_q,
                    waiting_score_w=normalized.waiting_score_w,
                    demand_score_d=normalized.demand_score_d,
                    density_category=normalized.density_category,
                    quality_status=quality_status,
                )
            )

        return RoadMetrics(
            road_id=road,
            vehicle_counts=counts,
            queue_length=queue_length,
            vehicles_arriving=max(0, obs.vehicles_arriving),
            vehicles_served=max(0, obs.vehicles_served),
            total_arrived=max(0, obs.total_arrived),
            total_served=max(0, obs.total_served),
            estimated_queue_meters=queue_meters,
            waiting_time_seconds=round(total_wait_f, 1),
            avg_wait_seconds=round(avg_wait_f, 1),
            max_wait_seconds=round(max_wait_f, 1),
            arrival_rate=round(arrival_f, 2),
            density_score=normalized.composite_density,
            emergency_detected=obs.emergency_detected,
            is_simulated=obs.is_simulated,
            normalized=normalized,
            data_quality=quality,
            rolling_summary=self._build_rolling_summary(road),
        )

    def _sanitize_number(
        self,
        value: float | int | None,
        *,
        name: str,
        max_cap: float,
    ) -> tuple[float, list[str]]:
        anomalies: list[str] = []
        if value is None:
            anomalies.append(f"missing_{name}")
            return 0.0, anomalies

        num = float(value)
        if math.isnan(num) or math.isinf(num):
            anomalies.append(f"non_finite_{name}")
            return 0.0, anomalies
        if num < 0.0:
            anomalies.append(f"negative_{name}")
            return 0.0, anomalies
        if num > max_cap:
            anomalies.append(f"outlier_{name}")
            return max_cap, anomalies
        return num, anomalies

    def _build_rolling_summary(self, road: RoadId) -> RoadRollingSummary:
        samples = self._history[road]
        n = len(samples)
        if n == 0:
            return RoadRollingSummary()
        return RoadRollingSummary(
            sample_count=n,
            rolling_avg_vehicles=round(sum(s.vehicle_count for s in samples) / n, 2),
            rolling_avg_queue=round(sum(s.queue_length for s in samples) / n, 2),
            rolling_avg_wait=round(sum(s.avg_wait_seconds for s in samples) / n, 2),
        )
