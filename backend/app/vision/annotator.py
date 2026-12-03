"""Frame resizing, polygon/box annotation, and JPEG preview encoding."""

from dataclasses import dataclass
from typing import Any

from app.schemas.traffic import RoadId
from app.schemas.vision import (
    DetectedVehicleClass,
    IntersectionCalibration,
    VehicleDetection,
)
from app.vision.calibration import scale_points

CLASS_BGR_COLORS: dict[DetectedVehicleClass, tuple[int, int, int]] = {
    "car": (200, 212, 45),         # Teal
    "motorcycle": (248, 189, 56),  # Cyan/Sky
    "bus": (11, 158, 245),         # Amber
    "truck": (241, 102, 99),       # Indigo/Blue-violet
}

ROAD_BGR_COLORS: dict[RoadId, tuple[int, int, int]] = {
    RoadId.NORTH: (212, 184, 20),  # Teal-cyan
    RoadId.EAST: (248, 189, 56),   # Sky blue
    RoadId.SOUTH: (129, 185, 16),  # Emerald
    RoadId.WEST: (36, 191, 251),   # Amber
}


@dataclass
class FallbackFrame:
    """Lightweight frame representation used when OpenCV/numpy are not installed."""

    width: int
    height: int
    label: str = "SIMULATED PREVIEW"
    annotations: list[str] | None = None

    @property
    def shape(self) -> tuple[int, int, int]:
        return (self.height, self.width, 3)


def resize_frame(frame: Any, width: int, height: int) -> Any:
    """Resize a video frame to target (width, height) dimensions."""
    if isinstance(frame, FallbackFrame):
        return FallbackFrame(width=width, height=height, label=frame.label)

    try:
        import cv2  # type: ignore[import-not-found]
    except ImportError:
        return frame

    if hasattr(frame, "shape") and frame.shape[1] == width and frame.shape[0] == height:
        return frame
    return cv2.resize(frame, (width, height), interpolation=cv2.INTER_AREA)


def draw_detections(
    frame: Any,
    detections: list[VehicleDetection],
    *,
    banner_text: str | None = None,
    calibration: IntersectionCalibration | None = None,
) -> Any:
    """Return a copy of the frame with road polygons, tracking IDs, and bounding boxes."""
    if isinstance(frame, FallbackFrame):
        labels = [
            f"{d.vehicle_class} {int(d.confidence * 100)}%"
            + (f" #{d.track_id}" if d.track_id else "")
            + (f" [{d.assigned_road.value}]" if d.assigned_road else "")
            for d in detections
        ]
        return FallbackFrame(
            width=frame.width,
            height=frame.height,
            label=banner_text or frame.label,
            annotations=labels,
        )

    try:
        import cv2  # type: ignore[import-not-found]
        import numpy as np  # type: ignore[import-not-found]
    except ImportError:
        return frame

    annotated = frame.copy()
    frame_h, frame_w = annotated.shape[:2]

    # 1. Draw calibrated four-road polygons and counting lines
    if calibration is not None:
        overlay = annotated.copy()
        for road_id in (RoadId.NORTH, RoadId.EAST, RoadId.SOUTH, RoadId.WEST):
            region = calibration.regions[road_id]
            if not region.calibrated or len(region.polygon) < 3:
                continue

            color = ROAD_BGR_COLORS[road_id]
            scaled_poly = scale_points(
                region.polygon,
                calibration.frame_width,
                calibration.frame_height,
                frame_w,
                frame_h,
            )
            pts = np.array(
                [[int(p.x), int(p.y)] for p in scaled_poly],
                dtype=np.int32,
            )
            cv2.fillPoly(overlay, [pts], color)
            cv2.polylines(annotated, [pts], isClosed=True, color=color, thickness=2)

            label_x, label_y = int(pts[0][0]) + 6, max(18, int(pts[0][1]) + 18)
            cv2.putText(
                annotated,
                road_id.value.upper(),
                (label_x, label_y),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.45,
                color,
                1,
                cv2.LINE_AA,
            )

            if len(region.counting_line) == 2:
                scaled_line = scale_points(
                    region.counting_line,
                    calibration.frame_width,
                    calibration.frame_height,
                    frame_w,
                    frame_h,
                )
                cv2.line(
                    annotated,
                    (int(scaled_line[0].x), int(scaled_line[0].y)),
                    (int(scaled_line[1].x), int(scaled_line[1].y)),
                    (255, 255, 255),
                    2,
                )

        cv2.addWeighted(overlay, 0.14, annotated, 0.86, 0, annotated)

    # 2. Draw bounding boxes with class, confidence, track ID, and assigned road
    for det in detections:
        color = CLASS_BGR_COLORS[det.vehicle_class]
        x1, y1 = int(det.bbox.x1), int(det.bbox.y1)
        x2, y2 = int(det.bbox.x2), int(det.bbox.y2)

        cv2.rectangle(annotated, (x1, y1), (x2, y2), color, 2)
        tag = f"{det.vehicle_class.upper()} {int(det.confidence * 100)}%"
        if det.track_id is not None:
            tag = f"#{det.track_id} {tag}"
        if det.assigned_road is not None:
            tag = f"{tag} [{det.assigned_road.value.upper()}]"

        text_y = max(18, y1 - 6)
        cv2.putText(
            annotated,
            tag,
            (x1, text_y),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.45,
            color,
            1,
            cv2.LINE_AA,
        )

    if banner_text:
        cv2.putText(
            annotated,
            banner_text,
            (12, 24),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.52,
            (212, 244, 153),
            1,
            cv2.LINE_AA,
        )

    return annotated


def encode_preview_jpeg(frame: Any) -> bytes:
    """Encode an annotated frame into JPEG bytes (or SVG fallback if OpenCV absent)."""
    if isinstance(frame, FallbackFrame):
        items = "".join(
            f'<text x="20" y="{56 + i * 22}" fill="#2dd4bf" font-size="14">{txt}</text>'
            for i, txt in enumerate(frame.annotations or ["No detections"])
        )
        svg = (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{frame.width}" height="{frame.height}">'
            f'<rect width="100%" height="100%" fill="#0b1220"/>'
            f'<text x="20" y="28" fill="#38bdf8" font-size="16" font-weight="bold">{frame.label}</text>'
            f"{items}</svg>"
        )
        return svg.encode("utf-8")

    try:
        import cv2  # type: ignore[import-not-found]
    except ImportError:
        return b""

    ok, encoded = cv2.imencode(".jpg", frame)
    if not ok:
        return b""
    return bytes(encoded.tobytes())
