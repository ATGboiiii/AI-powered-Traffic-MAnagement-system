"""Multi-object vehicle tracker avoiding duplicate counting across frames."""

from dataclasses import dataclass, field
import math

from app.schemas.vision import BoundingBox, VehicleDetection
from app.vision.calibration import get_detection_anchor


def compute_iou(a: BoundingBox, b: BoundingBox) -> float:
    """Compute Intersection-over-Union (IoU) between two axis-aligned boxes."""
    inter_x1 = max(a.x1, b.x1)
    inter_y1 = max(a.y1, b.y1)
    inter_x2 = min(a.x2, b.x2)
    inter_y2 = min(a.y2, b.y2)

    inter_w = max(0.0, inter_x2 - inter_x1)
    inter_h = max(0.0, inter_y2 - inter_y1)
    inter_area = inter_w * inter_h
    if inter_area <= 0.0:
        return 0.0

    area_a = max(0.0, a.x2 - a.x1) * max(0.0, a.y2 - a.y1)
    area_b = max(0.0, b.x2 - b.x1) * max(0.0, b.y2 - b.y1)
    union = area_a + area_b - inter_area
    if union <= 0.0:
        return 0.0
    return inter_area / union


@dataclass
class TrackState:
    """Tracked vehicle state retained across consecutive frames."""

    track_id: int
    bbox: BoundingBox
    vehicle_class: str
    last_anchor: tuple[float, float]
    prev_anchor: tuple[float, float]
    age_since_seen: int = 0
    hits: int = 1
    displacement_px: float = 0.0
    history: list[tuple[float, float]] = field(default_factory=list)


class VehicleTracker:
    """Lightweight IoU + center-proximity tracker (ByteTrack-compatible ID assignment)."""

    def __init__(
        self,
        *,
        iou_threshold: float = 0.25,
        max_center_distance_px: float = 65.0,
        max_age_frames: int = 5,
        stationary_threshold_px: float = 12.0,
    ) -> None:
        self._iou_threshold = iou_threshold
        self._max_center_distance_px = max_center_distance_px
        self._max_age_frames = max_age_frames
        self._stationary_threshold_px = stationary_threshold_px
        self._next_track_id = 1
        self._tracks: dict[int, TrackState] = {}

    def reset(self) -> None:
        """Clear all active tracks and reset track ID counter."""
        self._tracks.clear()
        self._next_track_id = 1

    def get_track(self, track_id: int) -> TrackState | None:
        """Return active TrackState by ID if present."""
        return self._tracks.get(track_id)

    def is_stationary(self, track_id: int) -> bool:
        """Return True if track moved less than stationary_threshold_px on last update."""
        state = self._tracks.get(track_id)
        if state is None:
            return True
        return state.displacement_px <= self._stationary_threshold_px

    def update(self, detections: list[VehicleDetection]) -> list[VehicleDetection]:
        """Associate detections to active tracks and attach persistent track_id values."""
        if not detections:
            self._age_unmatched(set())
            return []

        matched_track_ids: set[int] = set()
        matched_det_indices: set[int] = set()
        assignments: dict[int, int] = {}  # det_idx -> track_id

        # Build candidate (score, det_idx, track_id) pairs prioritizing IoU then proximity
        candidates: list[tuple[float, int, int]] = []
        for det_idx, det in enumerate(detections):
            ax, ay = get_detection_anchor(det.bbox)
            for track_id, track in self._tracks.items():
                iou = compute_iou(det.bbox, track.bbox)
                dist = math.hypot(
                    ax - track.last_anchor[0],
                    ay - track.last_anchor[1],
                )
                if iou >= self._iou_threshold or dist <= self._max_center_distance_px:
                    # Prefer higher IoU and smaller distance
                    score = iou * 2.0 + max(0.0, 1.0 - dist / max(1.0, self._max_center_distance_px))
                    candidates.append((score, det_idx, track_id))

        candidates.sort(key=lambda item: item[0], reverse=True)

        for _, det_idx, track_id in candidates:
            if det_idx in matched_det_indices or track_id in matched_track_ids:
                continue
            matched_det_indices.add(det_idx)
            matched_track_ids.add(track_id)
            assignments[det_idx] = track_id

        # Update matched tracks and create tracks for unmatched detections
        tracked_detections: list[VehicleDetection] = []
        for det_idx, det in enumerate(detections):
            anchor = get_detection_anchor(det.bbox)
            if det_idx in assignments:
                tid = assignments[det_idx]
                track = self._tracks[tid]
                displacement = math.hypot(
                    anchor[0] - track.last_anchor[0],
                    anchor[1] - track.last_anchor[1],
                )
                track.prev_anchor = track.last_anchor
                track.last_anchor = anchor
                track.bbox = det.bbox
                track.vehicle_class = det.vehicle_class
                track.age_since_seen = 0
                track.hits += 1
                track.displacement_px = displacement
                track.history.append(anchor)
                if len(track.history) > 16:
                    track.history.pop(0)
            else:
                tid = self._next_track_id
                self._next_track_id += 1
                self._tracks[tid] = TrackState(
                    track_id=tid,
                    bbox=det.bbox,
                    vehicle_class=det.vehicle_class,
                    last_anchor=anchor,
                    prev_anchor=anchor,
                    displacement_px=0.0,
                    history=[anchor],
                )

            tracked_detections.append(det.model_copy(update={"track_id": tid}))

        self._age_unmatched(matched_track_ids)
        return tracked_detections

    def _age_unmatched(self, matched_track_ids: set[int]) -> None:
        expired: list[int] = []
        for track_id, track in self._tracks.items():
            if track_id in matched_track_ids:
                continue
            track.age_since_seen += 1
            if track.age_since_seen > self._max_age_frames:
                expired.append(track_id)

        for track_id in expired:
            del self._tracks[track_id]
