"""Tests for four-road polygon calibration, tracking, smoothing, and unavailable states."""

import asyncio
from pathlib import Path

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app
from app.schemas.traffic import RoadId
from app.schemas.vision import (
    BoundingBox,
    IntersectionCalibration,
    Point2D,
    RoadPolygonConfig,
    VehicleDetection,
)
from app.services.vision_service import VisionService
from app.vision.calibration import (
    CalibrationStore,
    assign_detection_to_road,
    default_intersection_calibration,
)
from app.vision.detector import BaseVehicleDetector
from app.vision.region_estimator import RoadRegionEstimator
from app.vision.tracker import VehicleTracker


class _SequenceDetector(BaseVehicleDetector):
    """Test detector returning a deterministic sequence of per-frame detection lists."""

    def __init__(self, frames: list[list[VehicleDetection]]) -> None:
        self._frames = frames
        self._idx = 0
        self._loaded = False

    @property
    def backend_name(self) -> str:  # type: ignore[override]
        return "mock"

    @property
    def is_loaded(self) -> bool:
        return self._loaded

    def load(self) -> None:
        self._loaded = True

    def detect(
        self, frame: object, confidence_threshold: float = 0.35
    ) -> list[VehicleDetection]:
        if self._idx < len(self._frames):
            out = self._frames[self._idx]
            self._idx += 1
            return out
        return self._frames[-1] if self._frames else []


def _det(
    vclass: str, x1: float, y1: float, x2: float, y2: float, conf: float = 0.9
) -> VehicleDetection:
    return VehicleDetection(
        vehicle_class=vclass,  # type: ignore[arg-type]
        confidence=conf,
        bbox=BoundingBox(x1=x1, y1=y1, x2=x2, y2=y2),
        timestamp_utc="2026-12-03T00:00:00+00:00",
    )


def test_bottom_center_anchor_assigns_tall_vehicle_to_correct_road() -> None:
    """Tall bus extending vertically upward still maps to south road via bottom-center y2."""
    cal = default_intersection_calibration(width=640, height=360, calibrated=True)
    # South polygon covers y in [237.6, 350.0], x in [230.4, 409.6]
    # Bus top y1=120 reaches into north/center, while bottom y2=280 is inside South
    tall_bus = _det("bus", x1=280, y1=120, x2=340, y2=280)
    assigned = assign_detection_to_road(tall_bus, cal, frame_width=640, frame_height=360)
    assert assigned == RoadId.SOUTH

    # Proportional scaling check at 1280x720
    scaled_car = _det("car", x1=560, y1=80, x2=680, y2=180)
    assert assign_detection_to_road(scaled_car, cal, frame_width=1280, frame_height=720) == RoadId.NORTH


def test_tracking_prevents_double_counting_and_counts_crossings_once() -> None:
    """Same vehicle tracked across frames keeps one track_id and increments crossing once."""
    cal = default_intersection_calibration(width=640, height=360, calibrated=True)
    # North counting line sits at y = 122.4
    tracker = VehicleTracker()
    estimator = RoadRegionEstimator(rolling_window_size=3)

    # Frame 1: car above counting line (anchor y2=95)
    d1, m1 = estimator.process_frame(
        [_det("car", 290, 60, 340, 95)],
        tracker,
        cal,
        640,
        360,
    )
    assert len(d1) == 1
    tid = d1[0].track_id
    assert tid is not None
    assert m1[RoadId.NORTH].vehicle_count == 1
    assert m1[RoadId.NORTH].crossing_count == 0

    # Frame 2: same car moves across y=122.4 (anchor y2=126) -> 1 crossing counted
    d2, m2 = estimator.process_frame(
        [_det("car", 292, 90, 342, 126)],
        tracker,
        cal,
        640,
        360,
    )
    assert d2[0].track_id == tid
    assert m2[RoadId.NORTH].crossing_count == 1

    # Frame 3: car remains near line; crossing_count must NOT double-count same track_id
    d3, m3 = estimator.process_frame(
        [_det("car", 293, 92, 343, 125)],
        tracker,
        cal,
        640,
        360,
    )
    assert d3[0].track_id == tid
    assert m3[RoadId.NORTH].crossing_count == 1


def test_rolling_window_smooths_noisy_detector_dropouts() -> None:
    """Rolling window smooths transient 0-count dropout frames."""
    cal = default_intersection_calibration(width=640, height=360, calibrated=True).model_copy(
        update={"rolling_window_size": 4}
    )
    tracker = VehicleTracker()
    estimator = RoadRegionEstimator(rolling_window_size=4)

    north_car_1 = _det("car", 270, 40, 310, 80)
    north_car_2 = _det("motorcycle", 330, 50, 360, 90)

    estimator.process_frame([north_car_1, north_car_2], tracker, cal, 640, 360)
    estimator.process_frame([north_car_1, north_car_2], tracker, cal, 640, 360)
    # Momentary dropout frame: 0 detected
    _, m_drop = estimator.process_frame([], tracker, cal, 640, 360)
    # Recovery frame: 2 detected again
    _, m_rec = estimator.process_frame([north_car_1, north_car_2], tracker, cal, 640, 360)

    assert m_drop[RoadId.NORTH].vehicle_count == 0
    assert m_drop[RoadId.NORTH].smoothed_vehicle_count == 1.33
    assert m_rec[RoadId.NORTH].smoothed_vehicle_count == 1.5


def test_uncalibrated_road_and_stale_feed_mark_metrics_unavailable() -> None:
    """Uncalibrated roads and stale feeds report status='unavailable' with None counts."""

    async def _run() -> None:
        now = 100.0

        def fake_clock() -> float:
            return now

        cal = default_intersection_calibration(width=640, height=360, calibrated=True)
        # Mark WEST uncalibrated
        regions = dict(cal.regions)
        regions[RoadId.WEST] = RoadPolygonConfig(road_id=RoadId.WEST, calibrated=False)
        cal = cal.model_copy(update={"regions": regions, "stale_feed_threshold_seconds": 2.0})

        detector = _SequenceDetector([[_det("car", 280, 40, 330, 90)]])
        service = VisionService(
            Settings(app_env="test", vision_inference_interval_frames=1),
            detector=detector,
            calibration=cal,
            clock=fake_clock,
        )

        # Fresh frame at t=100.0
        result = await service.process_once()
        assert result.road_metrics[RoadId.NORTH].status == "available"
        assert result.road_metrics[RoadId.NORTH].vehicle_count == 1
        assert result.road_metrics[RoadId.WEST].status == "unavailable"
        assert result.road_metrics[RoadId.WEST].unavailable_reason == "not_calibrated"
        assert result.road_metrics[RoadId.WEST].vehicle_count is None
        assert result.road_metrics[RoadId.WEST].queue_length is None
        assert result.road_metrics[RoadId.WEST].class_counts is None
        assert result.road_metrics[RoadId.WEST].crossing_count is None

        # Advance clock past stale_feed_threshold_seconds (2.0s)
        now = 105.0
        stale_status = await service.get_status()
        assert stale_status.road_metrics[RoadId.NORTH].status == "unavailable"
        assert stale_status.road_metrics[RoadId.NORTH].unavailable_reason == "stale_feed"
        assert stale_status.road_metrics[RoadId.NORTH].vehicle_count is None
        assert stale_status.road_metrics[RoadId.WEST].unavailable_reason == "not_calibrated"

    asyncio.run(_run())


def test_calibration_rest_endpoints_and_persistence(tmp_path: Path) -> None:
    """Calibration REST endpoints persist polygons, clear individual roads, and reset."""
    cal_file = tmp_path / "road_calibration.json"
    settings = Settings(
        app_env="test",
        vision_calibration_path=str(cal_file),
        vision_upload_dir=str(tmp_path / "uploads"),
    )
    app = create_app(settings)

    with TestClient(app) as client:
        # GET default calibration
        resp = client.get("/api/vision/calibration")
        assert resp.status_code == 200
        assert resp.json()["assignment_rule"] == "bottom_center"
        assert resp.json()["regions"]["north"]["calibrated"] is True

        # DELETE single road -> becomes uncalibrated and unavailable
        cleared = client.delete("/api/vision/calibration/east")
        assert cleared.status_code == 200
        assert cleared.json()["regions"]["east"]["calibrated"] is False
        assert cal_file.exists()

        status_resp = client.get("/api/vision/status")
        assert status_resp.status_code == 200
        assert status_resp.json()["road_metrics"]["east"]["status"] == "unavailable"
        assert status_resp.json()["road_metrics"]["east"]["vehicle_count"] is None

        # PUT custom polygon for east
        updated = client.put(
            "/api/vision/calibration",
            json={
                "rolling_window_size": 4,
                "regions": {
                    "east": {
                        "road_id": "east",
                        "calibrated": True,
                        "polygon": [
                            {"x": 400, "y": 120},
                            {"x": 620, "y": 120},
                            {"x": 620, "y": 240},
                            {"x": 400, "y": 240},
                        ],
                        "counting_line": [
                            {"x": 400, "y": 120},
                            {"x": 400, "y": 240},
                        ],
                        "queue_length_meters_ref": 25.0,
                    }
                },
            },
        )
        assert updated.status_code == 200
        assert updated.json()["rolling_window_size"] == 4
        assert updated.json()["regions"]["east"]["calibrated"] is True

        # Reload from CalibrationStore confirms disk persistence
        loaded = CalibrationStore(cal_file).load()
        assert loaded.rolling_window_size == 4
        assert loaded.regions[RoadId.EAST].calibrated is True

        # Reset to uncalibrated marks all 4 roads unavailable
        blank = client.post("/api/vision/calibration/reset?calibrated=false")
        assert blank.status_code == 200
        assert all(
            not blank.json()["regions"][r]["calibrated"]
            for r in ("north", "east", "south", "west")
        )
