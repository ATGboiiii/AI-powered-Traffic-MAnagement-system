"""Traffic simulation orchestration service for TRAFFICMIND AI.

Coordinates the pure TrafficSimulationEngine (vehicle arrivals, queues, waiting
times, departures, and demonstration presets) with the phase timing preview and
live WebSocket broadcasting. The simulator never directly controls physical
traffic light hardware.
"""

import asyncio
import contextlib
from datetime import datetime, timezone
from typing import Literal
from uuid import uuid4

from app.core.config import Settings
from app.core.logging import get_logger
from app.intelligence.decision_engine import DecisionEngine
from app.intelligence.road_metrics_engine import RoadMetricsEngine
from app.schemas.traffic import (
    CongestionPrediction,
    DashboardSnapshot,
    EmergencyEvent,
    ManualEmergencyRequest,
    ManualEmergencyResponse,
    MetricsHistoryResponse,
    RoadId,
    RoadMetrics,
    SignalPhase,
    SimulationConfigResponse,
    SimulationConfigUpdate,
    SimulationControlResponse,
)
from app.services.health_service import build_system_health
from app.services.traffic_simulator import TrafficSimulationEngine
from app.services.websocket_manager import WebSocketManager

logger = get_logger(__name__)

DEFAULT_GREEN_SECONDS = 10
DEFAULT_YELLOW_SECONDS = 3
DEFAULT_ALL_RED_SECONDS = 2


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


class TrafficSimulationService:
    """Maintains simulated 4-road intersection state and broadcasts live snapshots."""

    def __init__(self, settings: Settings, ws_manager: WebSocketManager) -> None:
        self._settings = settings
        self._ws_manager = ws_manager
        self._lock = asyncio.Lock()
        self._task: asyncio.Task[None] | None = None
        self._running = False
        self._tick = 0

        self._engine = TrafficSimulationEngine(seed=settings.simulation_seed)
        self._metrics_engine = RoadMetricsEngine(history_size=30)
        self._decision_engine = DecisionEngine()
        self._latest_enriched_roads: dict[RoadId, RoadMetrics] | None = None

        self._active_axis: Literal["NS_AXIS", "EW_AXIS"] = "NS_AXIS"
        self._phase_state: Literal["green", "yellow", "all_red"] = "green"
        self._phase_remaining = DEFAULT_GREEN_SECONDS
        self._phase_duration = DEFAULT_GREEN_SECONDS
        self._cycle_number = 1

        self._emergency = EmergencyEvent(
            event_id=str(uuid4()),
            active=False,
            road_id=None,
            source="none",
            triggered_at_utc=None,
            cleared_at_utc=None,
            reason="No active emergency.",
            announcement_text=None,
        )

    @property
    def is_running(self) -> bool:
        """Return whether the background simulation tick loop is active."""
        return self._running

    async def start(self) -> SimulationControlResponse:
        """Start the background simulation loop if not already running."""
        async with self._lock:
            if self._running:
                snapshot = self._build_snapshot_locked()
                return SimulationControlResponse(
                    status="already_running",
                    simulation_running=True,
                    tick=self._tick,
                    message="Simulation loop is already running.",
                    snapshot=snapshot,
                )

            self._running = True
            self._task = asyncio.create_task(
                self._run_loop(),
                name="trafficmind-simulation-loop",
            )
            snapshot = self._build_snapshot_locked()
            logger.info("Simulation loop started at tick=%d", self._tick)

        await self._ws_manager.broadcast_snapshot(snapshot)
        return SimulationControlResponse(
            status="started",
            simulation_running=True,
            tick=snapshot.tick,
            message="Simulation loop started.",
            snapshot=snapshot,
        )

    async def stop(self) -> SimulationControlResponse:
        """Stop the background simulation loop safely."""
        task_to_cancel: asyncio.Task[None] | None = None

        async with self._lock:
            if not self._running:
                snapshot = self._build_snapshot_locked()
                return SimulationControlResponse(
                    status="already_stopped",
                    simulation_running=False,
                    tick=self._tick,
                    message="Simulation loop is already stopped.",
                    snapshot=snapshot,
                )

            self._running = False
            task_to_cancel = self._task
            self._task = None

        if task_to_cancel is not None:
            task_to_cancel.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await task_to_cancel

        async with self._lock:
            snapshot = self._build_snapshot_locked()
            logger.info("Simulation loop stopped at tick=%d", self._tick)

        await self._ws_manager.broadcast_snapshot(snapshot)
        return SimulationControlResponse(
            status="stopped",
            simulation_running=False,
            tick=snapshot.tick,
            message="Simulation loop stopped.",
            snapshot=snapshot,
        )

    async def shutdown(self) -> None:
        """Cleanly halt background tasks during application shutdown."""
        if self._running or self._task is not None:
            await self.stop()

    async def get_snapshot(self) -> DashboardSnapshot:
        """Return a consistent snapshot of the current simulated intersection."""
        async with self._lock:
            return self._build_snapshot_locked()

    async def get_config(self) -> SimulationConfigResponse:
        """Return current simulation preset, arrival rates, seed, and presets."""
        async with self._lock:
            snapshot = self._build_snapshot_locked()
            return SimulationConfigResponse(
                status="ok",
                active_preset=self._engine.active_preset,
                arrival_rates=self._engine.arrival_rates,
                seed=self._engine.seed,
                is_simulated=True,
                presets=self._engine.list_presets(),
                snapshot=snapshot,
            )

    async def get_metrics_history(self) -> MetricsHistoryResponse:
        """Return per-road rolling metric history from RoadMetricsEngine."""
        async with self._lock:
            return self._metrics_engine.get_history()

    async def update_config(
        self, update: SimulationConfigUpdate
    ) -> SimulationConfigResponse:
        """Apply a demonstration preset, arrival-rate update, or seed reset."""
        async with self._lock:
            if update.preset_id is not None:
                self._engine.apply_preset(update.preset_id, seed=update.seed)
                self._metrics_engine.reset_history()
                self._latest_enriched_roads = None
                logger.info(
                    "Simulation preset applied: preset=%s seed=%d",
                    update.preset_id.value,
                    self._engine.seed,
                )
            elif update.seed is not None:
                self._engine.apply_preset(self._engine.active_preset, seed=update.seed)
                self._metrics_engine.reset_history()
                self._latest_enriched_roads = None

            if update.arrival_rates is not None:
                self._engine.set_arrival_rates(update.arrival_rates)
                logger.info(
                    "Simulation arrival rates updated: %s",
                    {k.value: v for k, v in update.arrival_rates.items()},
                )

            snapshot = self._build_snapshot_locked()
            response = SimulationConfigResponse(
                status="updated",
                active_preset=self._engine.active_preset,
                arrival_rates=self._engine.arrival_rates,
                seed=self._engine.seed,
                is_simulated=True,
                presets=self._engine.list_presets(),
                snapshot=snapshot,
            )

        await self._ws_manager.broadcast_snapshot(snapshot)
        return response

    async def step_once(self) -> DashboardSnapshot:
        """Advance the simulation by one tick and broadcast the new snapshot."""
        async with self._lock:
            self._advance_tick_locked()
            snapshot = self._build_snapshot_locked()

        await self._ws_manager.broadcast_snapshot(snapshot)
        return snapshot

    async def handle_manual_emergency(
        self, request: ManualEmergencyRequest
    ) -> ManualEmergencyResponse:
        """Activate or clear a manual emergency priority event."""
        async with self._lock:
            now = _utc_now()
            if request.active:
                self._emergency = EmergencyEvent(
                    event_id=str(uuid4()),
                    active=True,
                    road_id=request.road_id,
                    source="manual",
                    triggered_at_utc=now,
                    cleared_at_utc=None,
                    reason=request.reason,
                    announcement_text=(
                        f"Emergency alert. Ambulance approaching from the {request.road_id.value} "
                        "road. Clearing intersection safely."
                    ),
                )
                target_axis: Literal["NS_AXIS", "EW_AXIS"] = (
                    "NS_AXIS"
                    if request.road_id in (RoadId.NORTH, RoadId.SOUTH)
                    else "EW_AXIS"
                )
                # Follow safe clearance: if conflicting axis is currently green, step down to yellow.
                if self._phase_state == "green" and self._active_axis != target_axis:
                    self._phase_state = "yellow"
                    self._phase_remaining = DEFAULT_YELLOW_SECONDS
                    self._phase_duration = DEFAULT_YELLOW_SECONDS

                logger.warning(
                    "Manual emergency activated on road=%s reason=%s",
                    request.road_id.value,
                    request.reason,
                )
                status_value: Literal["emergency_activated", "emergency_cleared"] = (
                    "emergency_activated"
                )
            else:
                self._emergency = EmergencyEvent(
                    event_id=self._emergency.event_id,
                    active=False,
                    road_id=None,
                    source="manual",
                    triggered_at_utc=self._emergency.triggered_at_utc,
                    cleared_at_utc=now,
                    reason=request.reason,
                    announcement_text=None,
                )
                logger.info("Manual emergency cleared reason=%s", request.reason)
                status_value = "emergency_cleared"

            snapshot = self._build_snapshot_locked()

        await self._ws_manager.broadcast_snapshot(snapshot)
        return ManualEmergencyResponse(
            status=status_value,
            emergency=snapshot.emergency,
            snapshot=snapshot,
        )

    async def _run_loop(self) -> None:
        """Background loop advancing simulation state at configured intervals."""
        interval = self._settings.simulation_tick_seconds
        try:
            while self._running:
                await asyncio.sleep(interval)
                if not self._running:
                    break
                await self.step_once()
        except asyncio.CancelledError:
            logger.debug("Simulation loop cancelled cleanly.")
            raise
        except Exception as exc:  # noqa: BLE001
            logger.exception("Simulation loop encountered an error: %s", exc)
            async with self._lock:
                self._running = False
                self._task = None

    def _advance_tick_locked(self) -> None:
        """Advance traffic queue physics and signal phase preview by 1 tick."""
        self._tick += 1

        # 1. Step pure vehicle simulation observing current lamp colors
        _, road_states = self._build_road_states_locked()
        emergency_road = self._emergency.road_id if self._emergency.active else None
        raw_roads = self._engine.step(
            road_states,
            dt_seconds=1.0,
            emergency_road=emergency_road,
        )
        # 2. Run RoadMetricsEngine (normalizes Q, W, D, classifies density, appends rolling history)
        self._latest_enriched_roads = self._metrics_engine.process_metrics_map(
            raw_roads,
            record_history=True,
        )

        # 2. Advance signal phase preview: green -> yellow -> all_red -> next green
        if self._phase_remaining > 1:
            self._phase_remaining -= 1
            return

        if self._phase_state == "green":
            self._phase_state = "yellow"
            self._phase_duration = DEFAULT_YELLOW_SECONDS
            self._phase_remaining = DEFAULT_YELLOW_SECONDS
        elif self._phase_state == "yellow":
            self._phase_state = "all_red"
            self._phase_duration = DEFAULT_ALL_RED_SECONDS
            self._phase_remaining = DEFAULT_ALL_RED_SECONDS
        else:
            if self._emergency.active and self._emergency.road_id is not None:
                self._active_axis = (
                    "NS_AXIS"
                    if self._emergency.road_id in (RoadId.NORTH, RoadId.SOUTH)
                    else "EW_AXIS"
                )
            else:
                self._active_axis = (
                    "EW_AXIS" if self._active_axis == "NS_AXIS" else "NS_AXIS"
                )

            self._phase_state = "green"
            self._phase_duration = DEFAULT_GREEN_SECONDS
            self._phase_remaining = DEFAULT_GREEN_SECONDS
            self._cycle_number += 1

    def _build_road_states_locked(
        self,
    ) -> tuple[list[RoadId], dict[RoadId, Literal["green", "yellow", "red"]]]:
        axis_roads = (
            [RoadId.NORTH, RoadId.SOUTH]
            if self._active_axis == "NS_AXIS"
            else [RoadId.EAST, RoadId.WEST]
        )

        road_states: dict[RoadId, Literal["green", "yellow", "red"]] = {
            RoadId.NORTH: "red",
            RoadId.EAST: "red",
            RoadId.SOUTH: "red",
            RoadId.WEST: "red",
        }

        if self._phase_state == "green":
            for road in axis_roads:
                road_states[road] = "green"
            return axis_roads, road_states

        if self._phase_state == "yellow":
            for road in axis_roads:
                road_states[road] = "yellow"
            return [], road_states

        return [], road_states

    def _build_snapshot_locked(self) -> DashboardSnapshot:
        now = _utc_now()
        active_green_roads, road_states = self._build_road_states_locked()
        emergency_road = self._emergency.road_id if self._emergency.active else None

        raw_roads = self._engine.snapshot_metrics(emergency_road=emergency_road)
        if self._latest_enriched_roads is None:
            roads = self._metrics_engine.process_metrics_map(
                raw_roads,
                record_history=True,
            )
            self._latest_enriched_roads = roads
        else:
            # Refresh without duplicating rolling history on read-only snapshot calls
            roads = self._metrics_engine.process_metrics_map(
                raw_roads,
                record_history=False,
            )
        predictions: dict[RoadId, CongestionPrediction] = {}

        for road in (RoadId.NORTH, RoadId.EAST, RoadId.SOUTH, RoadId.WEST):
            metrics = roads[road]
            arrival_pressure = min(0.35, metrics.normalized.demand_score_d * 0.45)
            red_penalty = 0.12 if road_states[road] == "red" else 0.0
            score = round(
                min(
                    1.0,
                    metrics.normalized.composite_density * 0.72
                    + arrival_pressure
                    + red_penalty,
                ),
                2,
            )

            level: Literal["low", "moderate", "high", "severe"]
            if score < 0.3:
                level = "low"
            elif score < 0.6:
                level = "moderate"
            elif score < 0.85:
                level = "high"
            else:
                level = "severe"

            predictions[road] = CongestionPrediction(
                road_id=road,
                horizon_seconds=45,
                predicted_level=level,
                congestion_score=score,
                confidence=0.76,
                source="simulation_heuristic",
            )

        signal_phase = SignalPhase(
            phase_id=self._active_axis,
            state=self._phase_state,
            active_green_roads=active_green_roads,
            road_states=road_states,
            remaining_seconds=self._phase_remaining,
            duration_seconds=self._phase_duration,
            is_emergency_override=self._emergency.active,
            cycle_number=self._cycle_number,
        )

        # Feed normalized Q/W/D metrics + predictions to DecisionEngine
        explanation = self._decision_engine.evaluate(
            roads=roads,
            predictions=predictions,
            signal_phase=signal_phase,
            emergency=self._emergency,
        )

        total_served = sum(m.total_served for m in roads.values())
        avg_wait = round(
            sum(m.avg_wait_seconds for m in roads.values()) / 4.0,
            1,
        )
        max_wait = round(
            max(m.max_wait_seconds for m in roads.values()),
            1,
        )

        health = build_system_health(
            self._settings,
            simulation_running=self._running,
        )

        return DashboardSnapshot(
            snapshot_id=str(uuid4()),
            timestamp_utc=now,
            tick=self._tick,
            simulation_running=self._running,
            is_simulated=True,
            data_source="simulation",
            active_preset=self._engine.active_preset,
            total_vehicles_served=total_served,
            intersection_avg_wait_seconds=avg_wait,
            intersection_max_wait_seconds=max_wait,
            roads=roads,
            signal_phase=signal_phase,
            predictions=predictions,
            emergency=self._emergency,
            decision_explanation=explanation,
            system_health=health,
        )
