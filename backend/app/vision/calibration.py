"""Four-road polygon calibration, geometry assignment, and JSON persistence."""

from pathlib import Path
from typing import Iterable

from app.schemas.traffic import RoadId
from app.schemas.vision import (
    BoundingBox,
    IntersectionCalibration,
    Point2D,
    RoadPolygonConfig,
    VehicleDetection,
)


def get_detection_anchor(bbox: BoundingBox) -> tuple[float, float]:
    """Return the documented bottom-center anchor point ((x1 + x2) / 2, y2).

    Using the bottom-center ground contact point prevents tall buses or trucks
    from spilling vertically into an adjacent road polygon.
    """
    return ((bbox.x1 + bbox.x2) / 2.0, bbox.y2)


def point_in_polygon(x: float, y: float, polygon: Iterable[Point2D]) -> bool:
    """Determine if point (x, y) lies inside or on a polygon using ray casting."""
    pts = list(polygon)
    n = len(pts)
    if n < 3:
        return False

    inside = False
    j = n - 1
    for i in range(n):
        xi, yi = pts[i].x, pts[i].y
        xj, yj = pts[j].x, pts[j].y

        # Treat points lying right on an edge/vertex as inside
        if _point_on_segment(x, y, xi, yi, xj, yj):
            return True

        intersects = ((yi > y) != (yj > y)) and (
            x < (xj - xi) * (y - yi) / ((yj - yi) or 1e-12) + xi
        )
        if intersects:
            inside = not inside
        j = i

    return inside


def _point_on_segment(
    px: float, py: float, ax: float, ay: float, bx: float, by: float
) -> bool:
    cross = (px - ax) * (by - ay) - (py - ay) * (bx - ax)
    if abs(cross) > 1e-6:
        return False
    return (
        min(ax, bx) - 1e-6 <= px <= max(ax, bx) + 1e-6
        and min(ay, by) - 1e-6 <= py <= max(ay, by) + 1e-6
    )


def segments_intersect(
    p1: tuple[float, float],
    p2: tuple[float, float],
    q1: tuple[float, float],
    q2: tuple[float, float],
) -> bool:
    """Return True if line segment p1->p2 intersects segment q1->q2."""

    def _orient(a: tuple[float, float], b: tuple[float, float], c: tuple[float, float]) -> float:
        return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])

    o1 = _orient(p1, p2, q1)
    o2 = _orient(p1, p2, q2)
    o3 = _orient(q1, q2, p1)
    o4 = _orient(q1, q2, p2)

    if (o1 > 0) != (o2 > 0) and (o3 > 0) != (o4 > 0):
        return True
    if abs(o1) <= 1e-6 and _point_on_segment(q1[0], q1[1], p1[0], p1[1], p2[0], p2[1]):
        return True
    if abs(o2) <= 1e-6 and _point_on_segment(q2[0], q2[1], p1[0], p1[1], p2[0], p2[1]):
        return True
    if abs(o3) <= 1e-6 and _point_on_segment(p1[0], p1[1], q1[0], q1[1], q2[0], q2[1]):
        return True
    if abs(o4) <= 1e-6 and _point_on_segment(p2[0], p2[1], q1[0], q1[1], q2[0], q2[1]):
        return True
    return False


def scale_points(
    points: list[Point2D],
    from_width: int,
    from_height: int,
    to_width: int,
    to_height: int,
) -> list[Point2D]:
    """Scale calibration coordinates proportionally to match active frame dimensions."""
    if from_width == to_width and from_height == to_height:
        return points
    sx = to_width / float(from_width)
    sy = to_height / float(from_height)
    return [Point2D(x=round(p.x * sx, 2), y=round(p.y * sy, 2)) for p in points]


def assign_detection_to_road(
    detection: VehicleDetection,
    calibration: IntersectionCalibration,
    frame_width: int,
    frame_height: int,
) -> RoadId | None:
    """Assign a detection to a calibrated road polygon via its bottom-center anchor."""
    ax, ay = get_detection_anchor(detection.bbox)

    for road_id in (RoadId.NORTH, RoadId.EAST, RoadId.SOUTH, RoadId.WEST):
        region = calibration.regions[road_id]
        if not region.calibrated or len(region.polygon) < 3:
            continue
        scaled_poly = scale_points(
            region.polygon,
            calibration.frame_width,
            calibration.frame_height,
            frame_width,
            frame_height,
        )
        if point_in_polygon(ax, ay, scaled_poly):
            return road_id

    return None


def default_intersection_calibration(
    *,
    width: int = 640,
    height: int = 360,
    calibrated: bool = True,
) -> IntersectionCalibration:
    """Return a default 4-way cross-intersection calibration (or blank uncalibrated)."""
    if not calibrated:
        return IntersectionCalibration(
            frame_width=width,
            frame_height=height,
            regions={
                road: RoadPolygonConfig(road_id=road, calibrated=False)
                for road in (RoadId.NORTH, RoadId.EAST, RoadId.SOUTH, RoadId.WEST)
            },
        )

    cx = width / 2.0
    cy = height / 2.0
    half_arm_x = width * 0.14
    half_arm_y = height * 0.16

    regions = {
        RoadId.NORTH: RoadPolygonConfig(
            road_id=RoadId.NORTH,
            calibrated=True,
            polygon=[
                Point2D(x=round(cx - half_arm_x, 1), y=10.0),
                Point2D(x=round(cx + half_arm_x, 1), y=10.0),
                Point2D(x=round(cx + half_arm_x, 1), y=round(cy - half_arm_y, 1)),
                Point2D(x=round(cx - half_arm_x, 1), y=round(cy - half_arm_y, 1)),
            ],
            counting_line=[
                Point2D(x=round(cx - half_arm_x, 1), y=round(cy - half_arm_y, 1)),
                Point2D(x=round(cx + half_arm_x, 1), y=round(cy - half_arm_y, 1)),
            ],
        ),
        RoadId.EAST: RoadPolygonConfig(
            road_id=RoadId.EAST,
            calibrated=True,
            polygon=[
                Point2D(x=round(cx + half_arm_x, 1), y=round(cy - half_arm_y, 1)),
                Point2D(x=float(width - 10), y=round(cy - half_arm_y, 1)),
                Point2D(x=float(width - 10), y=round(cy + half_arm_y, 1)),
                Point2D(x=round(cx + half_arm_x, 1), y=round(cy + half_arm_y, 1)),
            ],
            counting_line=[
                Point2D(x=round(cx + half_arm_x, 1), y=round(cy - half_arm_y, 1)),
                Point2D(x=round(cx + half_arm_x, 1), y=round(cy + half_arm_y, 1)),
            ],
        ),
        RoadId.SOUTH: RoadPolygonConfig(
            road_id=RoadId.SOUTH,
            calibrated=True,
            polygon=[
                Point2D(x=round(cx - half_arm_x, 1), y=round(cy + half_arm_y, 1)),
                Point2D(x=round(cx + half_arm_x, 1), y=round(cy + half_arm_y, 1)),
                Point2D(x=round(cx + half_arm_x, 1), y=float(height - 10)),
                Point2D(x=round(cx - half_arm_x, 1), y=float(height - 10)),
            ],
            counting_line=[
                Point2D(x=round(cx - half_arm_x, 1), y=round(cy + half_arm_y, 1)),
                Point2D(x=round(cx + half_arm_x, 1), y=round(cy + half_arm_y, 1)),
            ],
        ),
        RoadId.WEST: RoadPolygonConfig(
            road_id=RoadId.WEST,
            calibrated=True,
            polygon=[
                Point2D(x=10.0, y=round(cy - half_arm_y, 1)),
                Point2D(x=round(cx - half_arm_x, 1), y=round(cy - half_arm_y, 1)),
                Point2D(x=round(cx - half_arm_x, 1), y=round(cy + half_arm_y, 1)),
                Point2D(x=10.0, y=round(cy + half_arm_y, 1)),
            ],
            counting_line=[
                Point2D(x=round(cx - half_arm_x, 1), y=round(cy - half_arm_y, 1)),
                Point2D(x=round(cx - half_arm_x, 1), y=round(cy + half_arm_y, 1)),
            ],
        ),
    }

    return IntersectionCalibration(
        frame_width=width,
        frame_height=height,
        regions=regions,
    )


class CalibrationStore:
    """Loads and saves four-road polygon calibration to JSON."""

    def __init__(self, path: str | Path) -> None:
        self._path = Path(path)

    @property
    def path(self) -> Path:
        return self._path

    def load(
        self,
        *,
        default_width: int = 640,
        default_height: int = 360,
        default_stale_seconds: float = 3.0,
    ) -> IntersectionCalibration:
        """Load saved calibration from disk or return default 4-way layout."""
        if self._path.exists() and self._path.is_file():
            raw = self._path.read_text(encoding="utf-8")
            return IntersectionCalibration.model_validate_json(raw)

        calibration = default_intersection_calibration(
            width=default_width,
            height=default_height,
            calibrated=True,
        )
        return calibration.model_copy(
            update={"stale_feed_threshold_seconds": default_stale_seconds}
        )

    def save(self, calibration: IntersectionCalibration) -> None:
        """Persist validated calibration JSON to disk."""
        self._path.parent.mkdir(parents=True, exist_ok=True)
        self._path.write_text(
            calibration.model_dump_json(indent=2),
            encoding="utf-8",
        )
