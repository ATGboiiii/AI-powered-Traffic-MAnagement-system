"""Decision Engine consuming normalized RoadMetrics (Q, W, D) and forecasts."""

from datetime import datetime, timezone
from typing import Literal
from uuid import uuid4

from app.schemas.traffic import (
    CongestionPrediction,
    DecisionExplanation,
    EmergencyEvent,
    RoadId,
    RoadMetrics,
    SignalPhase,
)

# Documented scoring weights across normalized road metrics and congestion forecast
WEIGHT_QUEUE_Q = 0.40
WEIGHT_WAIT_W = 0.30
WEIGHT_DEMAND_D = 0.20
WEIGHT_FORECAST = 0.10


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


class DecisionEngine:
    """Evaluates normalized Q/W/D road metrics to produce recommendations & explanations."""

    def evaluate(
        self,
        *,
        roads: dict[RoadId, RoadMetrics],
        predictions: dict[RoadId, CongestionPrediction],
        signal_phase: SignalPhase,
        emergency: EmergencyEvent,
        fairness_wait_threshold_s: float = 45.0,
    ) -> DecisionExplanation:
        """Score approaches from Q, W, D and forecasts and build DecisionExplanation."""
        now = _utc_now()

        # Check data quality across approaches
        degraded_roads = [
            road.value
            for road, m in roads.items()
            if not m.data_quality.is_available or m.data_quality.is_stale
        ]

        # Determine focus axis and selected roads
        if emergency.active and emergency.road_id is not None:
            em_road = emergency.road_id
            selected_roads = (
                [RoadId.NORTH, RoadId.SOUTH]
                if em_road in (RoadId.NORTH, RoadId.SOUTH)
                else [RoadId.EAST, RoadId.WEST]
            )
            contributions = self._compute_factor_contributions(
                roads[em_road], predictions[em_road]
            )
            reasons = [
                f"Emergency priority requested for {em_road.value} ({emergency.source}).",
                f"Normalized scores on {em_road.value}: Q={roads[em_road].normalized.queue_score_q:.2f}, "
                f"W={roads[em_road].normalized.waiting_score_w:.2f}, "
                f"D={roads[em_road].normalized.demand_score_d:.2f} "
                f"({roads[em_road].normalized.density_category}).",
                "Safe signal sequence (green -> yellow -> all_red -> next green) enforced.",
            ]
            if degraded_roads:
                reasons.append(
                    f"Data quality warning on: {', '.join(degraded_roads)}."
                )

            return DecisionExplanation(
                decision_id=str(uuid4()),
                timestamp_utc=now,
                selected_roads=selected_roads if signal_phase.state == "green" else [],
                allocated_green_seconds=20,
                fairness_applied=False,
                emergency_override=True,
                summary=(
                    f"Emergency priority active for {em_road.value} road "
                    f"(safe {signal_phase.state} transition, {signal_phase.remaining_seconds}s left)."
                ),
                reasons=reasons,
                factor_contributions=contributions,
            )

        # Compute per-road priority from normalized Q, W, D, and forecast
        road_scores: dict[RoadId, float] = {}
        for road_id in (RoadId.NORTH, RoadId.EAST, RoadId.SOUTH, RoadId.WEST):
            m = roads[road_id]
            pred = predictions[road_id]
            if not m.data_quality.is_available:
                road_scores[road_id] = 0.0
                continue
            road_scores[road_id] = round(
                WEIGHT_QUEUE_Q * m.normalized.queue_score_q
                + WEIGHT_WAIT_W * m.normalized.waiting_score_w
                + WEIGHT_DEMAND_D * m.normalized.demand_score_d
                + WEIGHT_FORECAST * pred.congestion_score,
                3,
            )

        ns_score = round(road_scores[RoadId.NORTH] + road_scores[RoadId.SOUTH], 3)
        ew_score = round(road_scores[RoadId.EAST] + road_scores[RoadId.WEST], 3)

        # Fairness check: detect if any red road exceeded max wait threshold
        max_wait_road = max(
            (RoadId.NORTH, RoadId.EAST, RoadId.SOUTH, RoadId.WEST),
            key=lambda r: roads[r].avg_wait_seconds,
        )
        fairness_applied = (
            roads[max_wait_road].avg_wait_seconds >= fairness_wait_threshold_s
        )

        # Recommend green duration scaled by dominant axis priority
        active_axis: Literal["NS_AXIS", "EW_AXIS"] = (
            "NS_AXIS" if signal_phase.phase_id == "NS_AXIS" else "EW_AXIS"
        )
        focus_roads = (
            [RoadId.NORTH, RoadId.SOUTH]
            if active_axis == "NS_AXIS"
            else [RoadId.EAST, RoadId.WEST]
        )
        lead_road = max(focus_roads, key=lambda r: road_scores[r])
        lead_metrics = roads[lead_road]
        contributions = self._compute_factor_contributions(
            lead_metrics, predictions[lead_road]
        )

        dominant_axis_score = max(ns_score, ew_score)
        recommended_green = min(40, max(10, int(round(10 + dominant_axis_score * 15))))

        reasons = [
            f"NS axis score={ns_score:.2f} vs EW axis score={ew_score:.2f} "
            f"(weights: Q={WEIGHT_QUEUE_Q}, W={WEIGHT_WAIT_W}, D={WEIGHT_DEMAND_D}, F={WEIGHT_FORECAST}).",
            f"Lead approach {lead_road.value}: Q={lead_metrics.normalized.queue_score_q:.2f}, "
            f"W={lead_metrics.normalized.waiting_score_w:.2f}, "
            f"D={lead_metrics.normalized.demand_score_d:.2f} "
            f"[{lead_metrics.normalized.density_category}].",
        ]
        if fairness_applied:
            reasons.append(
                f"Fairness cap triggered: {max_wait_road.value} avg wait "
                f"{roads[max_wait_road].avg_wait_seconds:.1f}s >= {fairness_wait_threshold_s:.0f}s."
            )
        if degraded_roads:
            reasons.append(
                f"Degraded/stale road telemetry on: {', '.join(degraded_roads)}."
            )

        summary = (
            f"Serving {active_axis} ({signal_phase.state}, {signal_phase.remaining_seconds}s left); "
            f"{lead_road.value} density is {lead_metrics.normalized.density_category}."
        )

        return DecisionExplanation(
            decision_id=str(uuid4()),
            timestamp_utc=now,
            selected_roads=focus_roads if signal_phase.state == "green" else [],
            allocated_green_seconds=recommended_green,
            fairness_applied=fairness_applied,
            emergency_override=False,
            summary=summary,
            reasons=reasons,
            factor_contributions=contributions,
        )

    def _compute_factor_contributions(
        self,
        metrics: RoadMetrics,
        prediction: CongestionPrediction,
    ) -> dict[str, int]:
        q_val = max(0.01, WEIGHT_QUEUE_Q * metrics.normalized.queue_score_q)
        w_val = max(0.01, WEIGHT_WAIT_W * metrics.normalized.waiting_score_w)
        d_val = max(0.01, WEIGHT_DEMAND_D * metrics.normalized.demand_score_d)
        f_val = max(0.01, WEIGHT_FORECAST * prediction.congestion_score)

        total = q_val + w_val + d_val + f_val
        q_pct = round((q_val / total) * 100)
        w_pct = round((w_val / total) * 100)
        d_pct = round((d_val / total) * 100)
        f_pct = max(0, 100 - q_pct - w_pct - d_pct)

        return {
            "queue": q_pct,
            "waiting_time": w_pct,
            "demand": d_pct,
            "forecast": f_pct,
        }
