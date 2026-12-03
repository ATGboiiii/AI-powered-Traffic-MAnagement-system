"""Four-road region assignment, queue estimation, crossing counts, and rolling smoothing."""

from collections import deque

from app.schemas.traffic import RoadId
from app.schemas.vision import (
    DetectedVehicleClass,
    IntersectionCalibration,
    RoadVisionMetrics,
    VehicleDetection,
)
from app.vision.calibration import (
    assign_detection_to_road,
    scale_points,
    segments_intersect,
)
from app.vision.tracker import VehicleTracker

VEHICLE_LENGTH_METERS: dict[DetectedVehicleClass, float] = {
    "car": 4.5,
    "motorcycle": 2.2,
    "bus": 10.5,
    "truck": 9.0,
}


class RoadRegionEstimator:
    """Assigns tracked vehicles to N/E/S/W regions with smoothing and unavailable states."""

    def __init__(self, *, rolling_window_size: int = 5) -> None:
        self._window_size = max(1, rolling_window_size)
        self._count_windows: dict[RoadId, deque[int]] = {
            road: deque(maxlen=self._window_size)
            for road in (RoadId.NORTH, RoadId.EAST, RoadId.SOUTH, RoadId.WEST)
        }
        self._counted_crossings: dict[RoadId, set[int]] = {
            road: set()
            for road in (RoadId.NORTH, RoadId.EAST, RoadId.SOUTH, RoadId.WEST)
        }
        self._seen_in_road: dict[RoadId, set[int]] = {
            road: set()
            for road in (RoadId.NORTH, RoadId.EAST, RoadId.SOUTH, RoadId.WEST)
        }

    def set_window_size(self, window_size: int) -> None:
        """Update rolling smoothing window size, preserving recent history."""
        clamped = max(1, window_size)
        if clamped == self._window_size:
            return
        self._window_size = clamped
        for road in (RoadId.NORTH, RoadId.EAST, RoadId.SOUTH, RoadId.WEST):
            existing = list(self._count_windows[road])[-clamped:]
            self._count_windows[road] = deque(existing, maxlen=clamped)

    def reset(self) -> None:
        """Reset rolling windows and deduplicated crossing history."""
        for road in (RoadId.NORTH, RoadId.EAST, RoadId.SOUTH, RoadId.WEST):
            self._count_windows[road].clear()
            self._counted_crossings[road].clear()
            self._seen_in_road[road].clear()

    def process_frame(
        self,
        detections: list[VehicleDetection],
        tracker: VehicleTracker,
        calibration: IntersectionCalibration,
        frame_width: int,
        frame_height: int,
    ) -> tuple[list[VehicleDetection], dict[RoadId, RoadVisionMetrics]]:
        """Track detections, assign to roads, update crossings & smoothing, and build metrics."""
        self.set_window_size(calibration.rolling_window_size)

        tracked = tracker.update(detections)
        assigned_detections: list[VehicleDetection] = []
        per_road_unique: dict[RoadId, dict[int, VehicleDetection]] = {
            road: {}
            for road in (RoadId.NORTH, RoadId.EAST, RoadId.SOUTH, RoadId.WEST)
        }

        for det in tracked:
            road_id = assign_detection_to_road(
                det, calibration, frame_width, frame_height
            )
            updated_det = det.model_copy(update={"assigned_road": road_id})
            assigned_detections.append(updated_det)

            if road_id is not None and updated_det.track_id is not None:
                # Deduplicate same track_id within a single frame
                per_road_unique[road_id][updated_det.track_id] = updated_det
                self._seen_in_road[road_id].add(updated_det.track_id)

        # Update line-crossing counts without double-counting any track_id
        for road_id in (RoadId.NORTH, RoadId.EAST, RoadId.SOUTH, RoadId.WEST):
            region = calibration.regions[road_id]
            if not region.calibrated or len(region.polygon) < 3:
                continue

            if len(region.counting_line) == 2:
                scaled_line = scale_points(
                    region.counting_line,
                    calibration.frame_width,
                    calibration.frame_height,
                    frame_width,
                    frame_height,
                )
                l1 = (scaled_line[0].x, scaled_line[0].y)
                l2 = (scaled_line[1].x, scaled_line[1].y)

                # Check every track seen on this approach for line crossing
                for track_id in list(self._seen_in_road[road_id]):
                    if track_id in self._counted_crossings[road_id]:
                        continue
                    t_state = tracker.get_track(track_id)
                    if t_state is None:
                        continue
                    if segments_intersect(t_state.prev_anchor, t_state.last_anchor, l1, l2):
                        self._counted_crossings[road_id].add(track_id)

        metrics: dict[RoadId, RoadVisionMetrics] = {}
        for road_id in (RoadId.NORTH, RoadId.EAST, RoadId.SOUTH, RoadId.WEST):
            region = calibration.regions[road_id]
            if not region.calibrated or len(region.polygon) < 3:
                metrics[road_id] = RoadVisionMetrics(
                    road_id=road_id,
                    status="unavailable",
                    unavailable_reason="not_calibrated",
                    is_calibrated=False,
                )
                continue

            unique_dets = list(per_road_unique[road_id].values())
            raw_count = len(unique_dets)
            window = self._count_windows[road_id]
            window.append(raw_count)
            smoothed = round(sum(window) / float(len(window)), 2)

            class_counts: dict[DetectedVehicleClass, int] = {
                "car": 0,
                "motorcycle": 0,
                "bus": 0,
                "truck": 0,
            }
            queue_len = 0
            queue_meters = 0.0
            active_ids: list[int] = []

            for det in unique_dets:
                class_counts[det.vehicle_class] += 1
                if det.track_id is not None:
                    active_ids.append(det.track_id)
                    if tracker.is_stationary(det.track_id) or len(unique_dets) > 0:
                        queue_len += 1
                        queue_meters += VEHICLE_LENGTH_METERS[det.vehicle_class]

            metrics[road_id] = RoadVisionMetrics(
                road_id=road_id,
                status="available",
                unavailable_reason=None,
                is_calibrated=True,
                vehicle_count=raw_count,
                smoothed_vehicle_count=smoothed,
                queue_length=queue_len,
                estimated_queue_meters=round(queue_meters, 1),
                class_counts=class_counts,
                crossing_count=len(self._counted_crossings[road_id]),
                active_track_ids=sorted(active_ids),
            )

        return assigned_detections, metrics

    def mark_unavailable_if_stale(
        self,
        calibration: IntersectionCalibration,
        current_metrics: dict[RoadId, RoadVisionMetrics],
        *,
        is_stale: bool,
        reason: str = "stale_feed",
    ) -> dict[RoadId, RoadVisionMetrics]:
        """Return metrics marked unavailable (with None counts) when feed is stale or uncalibrated."""
        resolved: dict[RoadId, RoadVisionMetrics] = {}
        for road_id in (RoadId.NORTH, RoadId.EAST, RoadId.SOUTH, RoadId.WEST):
            region = calibration.regions[road_id]
            if not region.calibrated or len(region.polygon) < 3:
                resolved[road_id] = RoadVisionMetrics(
                    road_id=road_id,
                    status="unavailable",
                    unavailable_reason="not_calibrated",
                    is_calibrated=False,
                )
            elif is_stale:
                resolved[road_id] = RoadVisionMetrics(
                    road_id=road_id,
                    status="unavailable",
                    unavailable_reason="stale_feed" if reason == "stale_feed" else "vision_stopped",  # type: ignore[arg-type]
                    is_calibrated=True,
                )
            elif road_id in current_metrics:
                resolved[road_id] = current_metrics[road_id]
            else:
                resolved[road_id] = RoadVisionMetrics(
                    road_id=road_id,
                    status="unavailable",
                    unavailable_reason="stale_feed",
                    is_calibrated=True,
                )
        return resolved
