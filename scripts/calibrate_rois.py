"""Interactive OpenCV polygon calibration utility for TRAFFICMIND AI.

Usage (from trafficmind-ai/):
  .\.venv\Scripts\python.exe scripts\calibrate_rois.py --camera 0
  .\.venv\Scripts\python.exe scripts\calibrate_rois.py --video path\to\video.mp4
"""

import argparse
from pathlib import Path
import sys

BACKEND_DIR = Path(__file__).resolve().parent.parent / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.schemas.traffic import RoadId  # noqa: E402
from app.schemas.vision import IntersectionCalibration, Point2D, RoadPolygonConfig  # noqa: E402
from app.vision.calibration import CalibrationStore, default_intersection_calibration  # noqa: E402

ROAD_ORDER = [RoadId.NORTH, RoadId.EAST, RoadId.SOUTH, RoadId.WEST]


def run_interactive_calibration(
    *,
    camera_index: int,
    video_path: str | None,
    output_path: Path,
    width: int,
    height: int,
) -> None:
    """Open an OpenCV window so the operator can click polygon vertices per road."""
    import cv2
    import numpy as np

    cap = cv2.VideoCapture(video_path if video_path else camera_index)
    if not cap.isOpened():
        raise RuntimeError(
            f"Unable to open capture source ({video_path or f'camera {camera_index}'})."
        )
    ok, frame = cap.read()
    cap.release()
    if not ok or frame is None:
        raise RuntimeError("Failed to read a calibration frame from source.")

    frame = cv2.resize(frame, (width, height))
    store = CalibrationStore(output_path)
    calibration: IntersectionCalibration = default_intersection_calibration(
        width=width, height=height, calibrated=False
    )

    current_idx = 0
    current_points: list[tuple[int, int]] = []

    def on_mouse(event: int, x: int, y: int, flags: int, param: object) -> None:
        if event == cv2.EVENT_LBUTTONDOWN:
            current_points.append((x, y))
        elif event == cv2.EVENT_RBUTTONDOWN and current_points:
            current_points.pop()

    window_name = "TRAFFICMIND AI - Road Polygon Calibration"
    cv2.namedWindow(window_name)
    cv2.setMouseCallback(window_name, on_mouse)

    print("Calibration controls:")
    print("  Left-click  : Add polygon vertex for active road")
    print("  Right-click : Undo last vertex")
    print("  n           : Confirm current road (>=3 vertices) and move to next")
    print("  c           : Clear vertices for current road")
    print("  s           : Save calibration JSON and quit")
    print("  q           : Quit without saving")

    while True:
        canvas = frame.copy()
        active_road = ROAD_ORDER[current_idx]

        # Draw completed polygons
        for road_id in ROAD_ORDER:
            reg = calibration.regions[road_id]
            if reg.calibrated and len(reg.polygon) >= 3:
                pts = np.array([[int(p.x), int(p.y)] for p in reg.polygon], dtype=np.int32)
                cv2.polylines(canvas, [pts], True, (45, 212, 191), 2)

        # Draw active polygon in progress
        if current_points:
            pts = np.array(current_points, dtype=np.int32)
            cv2.polylines(canvas, [pts], False, (56, 189, 248), 2)
            for px, py in current_points:
                cv2.circle(canvas, (px, py), 4, (56, 189, 248), -1)

        cv2.putText(
            canvas,
            f"Calibrating: {active_road.value.upper()} ({len(current_points)} pts) | n=next, c=clear, s=save, q=quit",
            (12, 26),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.5,
            (255, 255, 255),
            1,
            cv2.LINE_AA,
        )
        cv2.imshow(window_name, canvas)

        key = cv2.waitKey(30) & 0xFF
        if key == ord("c"):
            current_points.clear()
        elif key == ord("n"):
            if len(current_points) >= 3:
                calibration.regions[active_road] = RoadPolygonConfig(
                    road_id=active_road,
                    calibrated=True,
                    polygon=[Point2D(x=float(px), y=float(py)) for px, py in current_points],
                )
                current_points.clear()
                current_idx = (current_idx + 1) % len(ROAD_ORDER)
            else:
                print(f"Need at least 3 points for {active_road.value}.")
        elif key == ord("s"):
            if len(current_points) >= 3:
                calibration.regions[active_road] = RoadPolygonConfig(
                    road_id=active_road,
                    calibrated=True,
                    polygon=[Point2D(x=float(px), y=float(py)) for px, py in current_points],
                )
            store.save(calibration)
            print(f"Saved calibration to {output_path}")
            break
        elif key == ord("q"):
            print("Calibration cancelled without saving.")
            break

    cv2.destroyAllWindows()


def main() -> None:
    parser = argparse.ArgumentParser(description="Calibrate N/E/S/W road polygons.")
    parser.add_argument("--camera", type=int, default=0, help="Webcam index.")
    parser.add_argument("--video", type=str, default=None, help="Optional video path.")
    parser.add_argument("--width", type=int, default=640, help="Calibration frame width.")
    parser.add_argument("--height", type=int, default=360, help="Calibration frame height.")
    parser.add_argument(
        "--output",
        type=Path,
        default=BACKEND_DIR / "data" / "road_calibration.json",
        help="Destination calibration JSON path.",
    )
    args = parser.parse_args()
    run_interactive_calibration(
        camera_index=args.camera,
        video_path=args.video,
        output_path=args.output,
        width=args.width,
        height=args.height,
    )


if __name__ == "__main__":
    main()
