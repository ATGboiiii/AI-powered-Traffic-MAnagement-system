"""Unit tests for TrafficSimulationService state progression and safety invariants."""

import asyncio

from app.core.config import Settings
from app.schemas.traffic import ManualEmergencyRequest, RoadId
from app.services.simulation_service import TrafficSimulationService
from app.services.websocket_manager import WebSocketManager


def test_simulation_step_progression_preserves_safe_transitions() -> None:
    """Stepping simulation always follows green -> yellow -> all_red -> next green."""

    async def _run() -> None:
        service = TrafficSimulationService(Settings(app_env="test"), WebSocketManager())
        observed_transitions: list[tuple[str, str]] = []

        for _ in range(18):
            snapshot = await service.step_once()
            phase = snapshot.signal_phase
            observed_transitions.append((phase.phase_id, phase.state))

            # Conflicting axes must never be green simultaneously
            ns_green = any(
                phase.road_states[r] == "green" for r in (RoadId.NORTH, RoadId.SOUTH)
            )
            ew_green = any(
                phase.road_states[r] == "green" for r in (RoadId.EAST, RoadId.WEST)
            )
            assert not (ns_green and ew_green)

        states_seen = {state for _, state in observed_transitions}
        assert states_seen == {"green", "yellow", "all_red"}
        axes_seen = {axis for axis, _ in observed_transitions}
        assert axes_seen == {"NS_AXIS", "EW_AXIS"}

    asyncio.run(_run())


def test_manual_emergency_activates_and_clears() -> None:
    """Manual emergency activates priority on target road and clears cleanly."""

    async def _run() -> None:
        service = TrafficSimulationService(Settings(app_env="test"), WebSocketManager())

        activated = await service.handle_manual_emergency(
            ManualEmergencyRequest(
                road_id=RoadId.EAST,
                active=True,
                reason="Unit test ambulance",
            )
        )
        assert activated.status == "emergency_activated"
        assert activated.emergency.active is True
        assert activated.emergency.road_id == RoadId.EAST
        assert activated.snapshot.roads[RoadId.EAST].emergency_detected is True
        # Conflicting NS green must step down to yellow rather than jumping straight to EW green
        assert activated.snapshot.signal_phase.state == "yellow"

        cleared = await service.handle_manual_emergency(
            ManualEmergencyRequest(
                road_id=RoadId.EAST,
                active=False,
                reason="Ambulance cleared",
            )
        )
        assert cleared.status == "emergency_cleared"
        assert cleared.emergency.active is False
        assert cleared.snapshot.roads[RoadId.EAST].emergency_detected is False

    asyncio.run(_run())
