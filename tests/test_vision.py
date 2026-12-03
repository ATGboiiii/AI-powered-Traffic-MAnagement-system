"""Tests for TRAFFICMIND AI computer vision pipeline using mock detections."""

import asyncio
from pathlib import Path
import time
from types import SimpleNamespace

from fastapi.testclient import TestClient
import pytest

from app.core.config import Settings
from app.main import create_app
from app.schemas.vision import BoundingBox, VehicleDetection, VisionConfigUpdate
from app.services.vision_service import VisionService
from app.vision.annotator import FallbackFrame, draw_detections, encode_preview_jpeg
from app.vision.detector import (
    BaseVehicleDetector,
    MockVehicleDetector,
    YOLOVehicleDetector,
)
from app.vision.exceptions import (
    MissingCameraError,
    MissingModelWeightsError,
    MissingVideoFileError,
    ModelInferenceError,
)
from app.vision.sources import BaseFrameSource, VideoFileFrameSource


class _CountingMockDetector(BaseVehicleDetector):
    """Spy detector counting load() and detect() invocations."""

    def __init__(self, *, fail_on_detect: bool = False) -> None:
        self.load_calls = 0
        self.detect_calls = 0
        self._loaded = False
        self._fail_on_detect = fail_on_detect

    @property
    def backend_name(self) -> str:  # type: ignore[override]
        return "mock"

    @property
    def is_loaded(self) -> bool:
        return self._loaded

    def load(self) -> None:
        self.load_calls += 1
        self._loaded = True

    def detect(
        self, frame: object, confidence_threshold: float = 0.35
    ) -> list[VehicleDetection]:
        self.detect_calls += 1
        if self._fail_on_detect:
            raise ModelInferenceError("Simulated inference crash")
        return [
            d
            for d in [
                VehicleDetection(
                    vehicle_class="car",
                    confidence=0.92,
                    bbox=BoundingBox(x1=10, y1=20, x2=110, y2=90),
                    timestamp_utc="2026-12-03T00:00:00+00:00",
                ),
                VehicleDetection(
                    vehicle_class="bus",
                    confidence=0.40,
                    bbox=BoundingBox(x1=140, y1=30, x2=280, y2=130),
                    timestamp_utc="2026-12-03T00:00:00+00:00",
                ),
            ]
            if d.confidence >= confidence_threshold
        ]


class _BrokenCameraSource(BaseFrameSource):
    def open(self) -> None:
        raise MissingCameraError("No physical webcam attached.")

    def read_frame(self) -> object:
        raise MissingCameraError("No physical webcam attached.")

    def close(self) -> None:
        return None


def test_mock_detector_filters_by_confidence_and_returns_vehicle_classes() -> None:
    """MockVehicleDetector returns typed detections and respects confidence threshold."""
    detector = MockVehicleDetector(seed=10)
    assert detector.is_loaded is False
    detector.load()
    assert detector.is_loaded is True

    frame = FallbackFrame(width=640, height=360)
    low_thresh = detector.detect(frame, confidence_threshold=0.20)
    high_thresh = detector.detect(frame, confidence_threshold=0.80)

    assert len(low_thresh) >= len(high_thresh)
    assert all(d.confidence >= 0.80 for d in high_thresh)
    assert {d.vehicle_class for d in low_thresh}.issuperset(
        {"car", "motorcycle", "bus", "truck"}
    )
    for det in low_thresh:
        assert det.bbox.x2 >= det.bbox.x1
        assert det.bbox.y2 >= det.bbox.y1
        assert det.timestamp_utc


def test_yolo_detector_handles_missing_weights_and_loads_once() -> None:
    """YOLOVehicleDetector raises MissingModelWeightsError and loads injected model once."""
    missing = YOLOVehicleDetector("ml/models/nonexistent_yolov8n.pt")
    with pytest.raises(MissingModelWeightsError):
        missing.load()

    # Verify COCO filtering and single-load behavior with fake YOLO model
    class _FakeTensor:
        def __init__(self, data: list[object]) -> None:
            self._data = data

        def tolist(self) -> list[object]:
            return self._data

    class _FakeYOLO:
        def __init__(self) -> None:
            self.predict_calls = 0

        def predict(self, **kwargs: object) -> list[object]:
            self.predict_calls += 1
            boxes = SimpleNamespace(
                xyxy=_FakeTensor([[10.0, 20.0, 90.0, 80.0], [5.0, 5.0, 25.0, 25.0]]),
                cls=_FakeTensor([2, 0]),  # 2=car, 0=person (filtered out)
                conf=_FakeTensor([0.88, 0.95]),
            )
            return [SimpleNamespace(boxes=boxes)]

    detector = YOLOVehicleDetector("ml/models/fake.pt")
    fake_model = _FakeYOLO()
    detector._model = fake_model  # inject mock model after single load
    detector.load()  # must be a no-op since already loaded

    dets_1 = detector.detect(FallbackFrame(640, 360), confidence_threshold=0.35)
    dets_2 = detector.detect(FallbackFrame(640, 360), confidence_threshold=0.35)
    assert fake_model.predict_calls == 2
    assert len(dets_1) == 1
    assert dets_1[0].vehicle_class == "car"
    assert dets_2[0].confidence == 0.88


def test_annotator_draws_boxes_and_encodes_preview() -> None:
    """Annotator returns preview bytes with vehicle labels for fallback and OpenCV frames."""
    det = VehicleDetection(
        vehicle_class="truck",
        confidence=0.84,
        bbox=BoundingBox(x1=50, y1=50, x2=200, y2=160),
        timestamp_utc="2026-12-03T00:00:00+00:00",
    )

    fallback = FallbackFrame(width=640, height=360)
    annotated_fallback = draw_detections(fallback, [det], banner_text="TEST PREVIEW")
    encoded_fallback = encode_preview_jpeg(annotated_fallback)
    assert len(encoded_fallback) > 0
    assert b"truck 84%" in encoded_fallback

    # Verify real OpenCV numpy array resizing, annotation, and JPEG encoding
    import numpy as np

    from app.vision.annotator import resize_frame

    np_frame = np.zeros((720, 1280, 3), dtype=np.uint8)
    resized = resize_frame(np_frame, 640, 360)
    assert resized.shape == (360, 640, 3)

    annotated_cv = draw_detections(resized, [det], banner_text="OPENCV PREVIEW")
    jpeg_bytes = encode_preview_jpeg(annotated_cv)
    assert jpeg_bytes.startswith(b"\xff\xd8\xff")


def test_vision_service_loads_once_and_respects_inference_interval() -> None:
    """VisionService loads model once and runs inference only every N frames."""

    async def _run() -> None:
        spy = _CountingMockDetector()
        settings = Settings(
            app_env="test",
            vision_source="simulation",
            vision_inference_interval_frames=3,
        )
        service = VisionService(settings, detector=spy)

        r1 = await service.process_once()  # frame 1 -> infer
        r2 = await service.process_once()  # frame 2 -> cached
        r3 = await service.process_once()  # frame 3 -> infer
        r4 = await service.process_once()  # frame 4 -> cached

        assert spy.load_calls == 1
        assert spy.detect_calls == 2
        assert r1.frame_id == 1 and r2.frame_id == 2 and r3.frame_id == 3 and r4.frame_id == 4
        assert r2.counts_by_class["car"] == 1
        assert r2.counts_by_class["bus"] == 1
        assert r1.is_simulated is True

        preview_bytes, media_type = await service.get_latest_preview()
        assert len(preview_bytes) > 0
        assert media_type in ("image/jpeg", "image/svg+xml")

    asyncio.run(_run())


def test_vision_service_handles_missing_camera_and_inference_error_gracefully() -> None:
    """Missing camera or inference failure degrades safely to simulation/mock fallback."""

    async def _run() -> None:
        # 1. Missing camera fallback
        service_cam = VisionService(
            Settings(app_env="test"),
            frame_source=_BrokenCameraSource(),
            fallback_on_error=True,
        )
        status = await service_cam.start()
        assert status.status == "degraded"
        assert status.last_error is not None
        assert "No physical webcam attached" in status.last_error
        await service_cam.stop()

        # 2. Inference failure fallback
        failing_detector = _CountingMockDetector(fail_on_detect=True)
        service_inf = VisionService(
            Settings(app_env="test"),
            detector=failing_detector,
            fallback_on_error=True,
        )
        result = await service_inf.process_once()
        status_inf = await service_inf.get_status()
        assert status_inf.status == "degraded"
        assert "Simulated inference crash" in (status_inf.last_error or "")
        assert result.detector_backend == "mock"

        # 3. Missing video file raises MissingVideoFileError when opened directly
        with pytest.raises(MissingVideoFileError):
            VideoFileFrameSource("ml/data/does_not_exist.mp4").open()

    asyncio.run(_run())


def test_vision_rest_endpoints_non_blocking_and_upload(tmp_path: Path) -> None:
    """Vision REST endpoints start/stop worker, update config, upload video, and serve preview."""
    settings = Settings(
        app_env="test",
        vision_upload_dir=str(tmp_path / "uploads"),
    )
    app = create_app(settings)

    with TestClient(app) as client:
        # Initial standby status
        st = client.get("/api/vision/status")
        assert st.status_code == 200
        assert st.json()["status"] == "standby"
        assert st.json()["config"]["source_type"] == "simulation"

        # Update confidence threshold, resize, and interval
        cfg = client.post(
            "/api/vision/config",
            json={
                "confidence_threshold": 0.55,
                "resize_width": 480,
                "resize_height": 270,
                "inference_interval_frames": 4,
            },
        )
        assert cfg.status_code == 200
        assert cfg.json()["config"]["confidence_threshold"] == 0.55
        assert cfg.json()["config"]["resize_width"] == 480
        assert cfg.json()["config"]["inference_interval_frames"] == 4

        # Start non-blocking worker and verify /health stays responsive immediately
        started = client.post("/api/vision/start")
        assert started.status_code == 200
        assert started.json()["running"] is True

        time.sleep(0.25)
        health = client.get("/health")
        assert health.status_code == 200

        # Preview endpoint returns annotated bytes
        preview = client.get("/api/vision/preview")
        assert preview.status_code == 200
        assert len(preview.content) > 0

        # Upload simulated video bytes and verify file persisted
        upload = client.post(
            "/api/vision/upload",
            files={"file": ("sample_traffic.mp4", b"fake-mp4-bytes", "video/mp4")},
        )
        assert upload.status_code == 200
        assert (tmp_path / "uploads" / "sample_traffic.mp4").exists()

        stopped = client.post("/api/vision/stop")
        assert stopped.status_code == 200
        assert stopped.json()["running"] is False
