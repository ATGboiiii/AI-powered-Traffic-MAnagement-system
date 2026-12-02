"""Mock traffic simulation service for backend foundation and live WebSocket feeds.

Note: This service supplies deterministic mock simulation snapshots so the API,
WebSocket stream, and dashboard can run before CV, ML, and safety-controller
modules are implemented in subsequent phases.
"""

import asyncio
import contextlib
from datetime import datetime, timezone
from typing import Literal
from uuid import uuid4

from app.core.config import Settings
from app.core.logging import get_logger
from app.schemas.traffic import (
    CongestionPrediction,
    DashboardSnapshot,
    DecisionExplanation,
    EmergencyEvent,
    ManualEmergencyRequest,
    ManualEmergencyResponse,
    RoadId,
    RoadMetrics,
    SignalPhase,
    SimulationControlResponse,
    VehicleCounts,
)
from app.services.health_service import build_system_health
from app.services.websocket_manager import WebSocketManager

logger = get_logger(__name__)

DEFAULT_GREEN_SECONDS = 10
DEFAULT_YELLOW_SECONDS = 3
DEFAULT_ALL_RED_SECONDS = 2


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


class TrafficSimulationService:
    """Maintains mock 4-road traffic state and drives periodic WebSocket updates."""

    def __init__(self, settings: Settings, ws_manager: WebSocketManager) -> None:
        self._settings = settings
        self._ws_manager = ws_manager
        self._lock = asyncio.Lock()
        self._task: asyncio.Task[None] | None = None
        self._running = False
        self._tick = 0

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

        # Deterministic baseline mock road metrics per approach
        self._mock_cars: dict[RoadId, int] = {
            RoadId.NORTH: 6,
            RoadId.EAST: 4,
            RoadId.SOUTH: 5,
            RoadId.WEST: 3,
        }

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
        """Advance mock traffic counts and signal phase safely by 1 second/tick."""
        self._tick += 1

        # Vary mock traffic deterministically across approaches
        for idx, road in enumerate((RoadId.NORTH, RoadId.EAST, RoadId.SOUTH, RoadId.WEST)):
            is_green = self._is_road_green_locked(road)
            delta = -1 if is_green and self._mock_cars[road] > 1 else ((self._tick + idx) % 3 == 0)
            updated = max(0, min(18, self._mock_cars[road] + int(delta)))
            self._mock_cars[road] = updated

        # Advance signal phase state machine: green -> yellow -> all_red -> next green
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
            # Transition from all_red to next green axis (prioritizing emergency axis if active)
            if self._emergency.active and self._emergency.road_id is not None:
                self._active_axis = (
                    "NS_AXIS"
                    if self._emergency.road_id in (RoadId.NORTH, RoadId.SOUTH)
                    else "EW_AXIS"
                )
            else:
                self._active_axis = "EW_AXIS" if self._active_axis == "NS_AXIS" else "NS_AXIS"

            self._phase_state = "green"
            self._phase_duration = DEFAULT_GREEN_SECONDS
            self._phase_remaining = DEFAULT_GREEN_SECONDS
            self._cycle_number += 1

    def _is_road_green_locked(self, road_id: RoadId) -> bool:
        if self._phase_state != "green":
            return False
        if self._active_axis == "NS_AXIS":
            return road_id in (RoadId.NORTH, RoadId.SOUTH)
        return road_id in (RoadId.EAST, RoadId.WEST)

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

        roads: dict[RoadId, RoadMetrics] = {}
        predictions: dict[RoadId, CongestionPrediction] = {}

        for idx, road in enumerate((RoadId.NORTH, RoadId.EAST, RoadId.SOUTH, RoadId.WEST)):
            cars = self._mock_cars[road]
            motorcycles = (cars + idx) % 4
            buses = 1 if (cars >= 7 and idx % 2 == 0) else 0
            trucks = 1 if (cars >= 9 and idx % 2 == 1) else 0
            ambulances = (
                1
                if (self._emergency.active and self._emergency.road_id == road)
                else 0
            )
            counts = VehicleCounts(
                cars=cars,
                motorcycles=motorcycles,
                buses=buses,
                trucks=trucks,
                ambulances=ambulances,
            )

            queue_len = max(0, counts.total - (2 if road_states[road] == "green" else 0))
            density = round(min(1.0, counts.total / 20.0), 2)
            roads[road] = RoadMetrics(
                road_id=road,
                vehicle_counts=counts,
                queue_length=queue_len,
                estimated_queue_meters=round(queue_len * 4.5, 1),
                avg_wait_seconds=round(0.0 if road_states[road] == "green" else queue_len * 3.2, 1),
                density_score=density,
                emergency_detected=ambulances > 0,
            )

            score = round(min(1.0, density * 0.85 + (0.12 if road_states[road] == "red" else 0.0)), 2)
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
                confidence=0.72,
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

        selected_roads = (
            [RoadId.NORTH, RoadId.SOUTH]
            if self._active_axis == "NS_AXIS"
            else [RoadId.EAST, RoadId.WEST]
        )
        if self._emergency.active and self._emergency.road_id is not None:
            summary = (
                f"Emergency priority active for {self._emergency.road_id.value} approach; "
                f"following safe {self._phase_state} transition."
            )
            reasons = [
                f"Emergency event source: {self._emergency.source}.",
                f"Reason: {self._emergency.reason}",
                "Mandatory yellow and all-red clearance transitions preserved.",
            ]
        else:
            summary = (
                f"Mock simulation serving {self._active_axis} ({self._phase_state}, "
                f"{self._phase_remaining}s remaining)."
            )
            reasons = [
                f"North/South combined total vehicles: "
                f"{roads[RoadId.NORTH].vehicle_counts.total + roads[RoadId.SOUTH].vehicle_counts.total}.",
                f"East/West combined total vehicles: "
                f"{roads[RoadId.EAST].vehicle_counts.total + roads[RoadId.WEST].vehicle_counts.total}.",
                "Mock simulation cycle active prior to Phase 2 adaptive & ML integration.",
            ]

        explanation = DecisionExplanation(
            decision_id=str(uuid4()),
            timestamp_utc=now,
            selected_roads=selected_roads if self._phase_state == "green" else [],
            allocated_green_seconds=DEFAULT_GREEN_SECONDS,
            fairness_applied=False,
            emergency_override=self._emergency.active,
            summary=summary,
            reasons=reasons,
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
            roads=roads,
            signal_phase=signal_phase,
            predictions=predictions,
            emergency=self._emergency,
            decision_explanation=explanation,
            system_health=health,
        )
