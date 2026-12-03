"""Non-blocking computer vision service for TRAFFICMIND AI.

Runs webcam/video-file capture, resizing, YOLO/mock inference, multi-object
tracking, and four-road region estimation on a dedicated background worker
thread so FastAPI's asyncio event loop is never blocked.
"""

import asyncio
from collections.abc import Callable
from datetime import datetime, timezone
from pathlib import Path
import threading
import time

from app.core.config import Settings
from app.core.logging import get_logger
from app.schemas.traffic import RoadId
from app.schemas.vision import (
    CalibrationUpdateRequest,
    DetectedVehicleClass,
    FrameDetectionResult,
    IntersectionCalibration,
    RoadPolygonConfig,
    RoadVisionMetrics,
    VehicleDetection,
    VisionConfig,
    VisionConfigUpdate,
    VisionStatusResponse,
)
from app.vision.annotator import (
    draw_detections,
    encode_preview_jpeg,
    resize_frame,
)
from app.vision.calibration import (
    CalibrationStore,
    default_intersection_calibration,
)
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
    VisionError,
)
from app.vision.region_estimator import RoadRegionEstimator
from app.vision.sources import (
    BaseFrameSource,
    SimulatedFrameSource,
    VideoFileFrameSource,
    WebcamFrameSource,
)
from app.vision.tracker import VehicleTracker

logger = get_logger(__name__)


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


class VisionService:
    """Thread-safe vision orchestrator supporting webcam, video file, and simulation mode."""

    def __init__(
        self,
        settings: Settings,
        *,
        detector: BaseVehicleDetector | None = None,
        frame_source: BaseFrameSource | None = None,
        calibration: IntersectionCalibration | None = None,
        fallback_on_error: bool = True,
        clock: Callable[[], float] | None = None,
    ) -> None:
        self._settings = settings
        self._fallback_on_error = fallback_on_error
        self._upload_dir = Path(settings.vision_upload_dir)
        self._clock = clock or time.monotonic

        self._calibration_store = CalibrationStore(settings.vision_calibration_path)
        self._calibration: IntersectionCalibration = (
            calibration
            or self._calibration_store.load(
                default_width=settings.vision_resize_width,
                default_height=settings.vision_resize_height,
                default_stale_seconds=settings.vision_stale_threshold_seconds,
            )
        )

        self._config = VisionConfig(
            source_type=settings.vision_source,
            detector_backend=settings.vision_detector,
            camera_index=settings.vision_camera_index,
            model_weights_path=settings.vision_model_path,
            confidence_threshold=settings.vision_confidence_threshold,
            resize_width=settings.vision_resize_width,
            resize_height=settings.vision_resize_height,
            inference_interval_frames=settings.vision_inference_interval_frames,
        )

        self._custom_detector = detector
        self._custom_source = frame_source
        self._detector: BaseVehicleDetector = detector or self._build_detector(
            self._config
        )
        self._source: BaseFrameSource = frame_source or self._build_source(
            self._config
        )

        self._tracker = VehicleTracker()
        self._estimator = RoadRegionEstimator(
            rolling_window_size=self._calibration.rolling_window_size
        )

        self._state_lock = threading.RLock()
        self._stop_event = threading.Event()
        self._worker: threading.Thread | None = None
        self._running = False
        self._frame_counter = 0
        self._last_frame_monotonic: float | None = None
        self._last_detections: list[VehicleDetection] = []
        self._latest_road_metrics: dict[RoadId, RoadVisionMetrics] = {}
        self._latest_result: FrameDetectionResult | None = None
        self._latest_preview_bytes: bytes = b""
        self._latest_preview_media_type: str = "image/jpeg"
        self._last_error: str | None = None
        self._warnings: list[str] = []

    @property
    def is_running(self) -> bool:
        """Return whether the background vision worker thread is active."""
        return self._running

    async def start(self) -> VisionStatusResponse:
        """Load detector once and start non-blocking background processing thread."""
        with self._state_lock:
            if self._running:
                return self._build_status_locked()

            self._stop_event.clear()
            self._last_error = None
            self._warnings = []

        await asyncio.to_thread(self._prepare_pipeline)

        with self._state_lock:
            self._running = True
            self._worker = threading.Thread(
                target=self._worker_loop,
                name="trafficmind-vision-worker",
                daemon=True,
            )
            self._worker.start()
            logger.info(
                "Vision worker started (source=%s, detector=%s)",
                self._config.source_type,
                self._detector.backend_name,
            )
            return self._build_status_locked()

    async def stop(self) -> VisionStatusResponse:
        """Stop the background vision worker thread and release capture resources."""
        worker: threading.Thread | None = None
        with self._state_lock:
            if not self._running:
                return self._build_status_locked()
            self._running = False
            self._stop_event.set()
            worker = self._worker
            self._worker = None

        if worker is not None:
            await asyncio.to_thread(worker.join, 3.0)

        await asyncio.to_thread(self._source.close)
        with self._state_lock:
            logger.info("Vision worker stopped.")
            return self._build_status_locked()

    async def shutdown(self) -> None:
        """Cleanly stop vision processing during application shutdown."""
        if self._running or self._worker is not None:
            await self.stop()
        else:
            self._source.close()

    async def get_status(self) -> VisionStatusResponse:
        """Return current vision status, calibration, road metrics, and latest detections."""
        with self._state_lock:
            return self._build_status_locked()

    async def get_calibration(self) -> IntersectionCalibration:
        """Return the active four-road polygon calibration."""
        with self._state_lock:
            return self._calibration

    async def update_calibration(
        self, update: CalibrationUpdateRequest
    ) -> IntersectionCalibration:
        """Update and persist four-road polygon regions or estimation parameters."""
        with self._state_lock:
            data = self._calibration.model_dump()
            if update.frame_width is not None:
                data["frame_width"] = update.frame_width
            if update.frame_height is not None:
                data["frame_height"] = update.frame_height
            if update.rolling_window_size is not None:
                data["rolling_window_size"] = update.rolling_window_size
            if update.stale_feed_threshold_seconds is not None:
                data["stale_feed_threshold_seconds"] = update.stale_feed_threshold_seconds
            if update.regions is not None:
                merged_regions = dict(self._calibration.regions)
                for road_id, poly_cfg in update.regions.items():
                    merged_regions[road_id] = poly_cfg
                data["regions"] = merged_regions

            self._calibration = IntersectionCalibration.model_validate(data)
            self._calibration_store.save(self._calibration)
            self._estimator.reset()
            self._estimator.set_window_size(self._calibration.rolling_window_size)
            return self._calibration

    async def reset_calibration(
        self, *, calibrated: bool = True
    ) -> IntersectionCalibration:
        """Reset calibration to default 4-way polygons or mark all roads uncalibrated."""
        with self._state_lock:
            self._calibration = default_intersection_calibration(
                width=self._config.resize_width,
                height=self._config.resize_height,
                calibrated=calibrated,
            ).model_copy(
                update={
                    "stale_feed_threshold_seconds": self._calibration.stale_feed_threshold_seconds,
                    "rolling_window_size": self._calibration.rolling_window_size,
                }
            )
            self._calibration_store.save(self._calibration)
            self._estimator.reset()
            self._tracker.reset()
            return self._calibration

    async def clear_road_calibration(
        self, road_id: RoadId
    ) -> IntersectionCalibration:
        """Mark a single road region uncalibrated (metrics become unavailable)."""
        with self._state_lock:
            updated_regions = dict(self._calibration.regions)
            updated_regions[road_id] = RoadPolygonConfig(
                road_id=road_id,
                calibrated=False,
                polygon=[],
                counting_line=[],
            )
            self._calibration = self._calibration.model_copy(
                update={"regions": updated_regions}
            )
            self._calibration_store.save(self._calibration)
            self._estimator.reset()
            return self._calibration

    async def get_latest_preview(self) -> tuple[bytes, str]:
        """Return latest annotated preview frame bytes and media type."""
        with self._state_lock:
            if self._latest_preview_bytes:
                return self._latest_preview_bytes, self._latest_preview_media_type

        await self.process_once()
        with self._state_lock:
            return self._latest_preview_bytes, self._latest_preview_media_type

    async def update_config(
        self, update: VisionConfigUpdate
    ) -> VisionStatusResponse:
        """Update vision parameters and rebuild source/detector only when needed."""
        was_running = self._running
        if was_running:
            await self.stop()

        with self._state_lock:
            prev = self._config
            new_data = prev.model_dump()
            for key, value in update.model_dump(exclude_none=True).items():
                new_data[key] = value
            self._config = VisionConfig(**new_data)
            self._last_error = None
            self._warnings = []

            if self._custom_detector is None and (
                self._config.detector_backend != prev.detector_backend
                or self._config.model_weights_path != prev.model_weights_path
            ):
                self._detector.unload()
                self._detector = self._build_detector(self._config)

            if self._custom_source is None and (
                self._config.source_type != prev.source_type
                or self._config.camera_index != prev.camera_index
                or self._config.video_path != prev.video_path
                or self._config.resize_width != prev.resize_width
                or self._config.resize_height != prev.resize_height
            ):
                self._source.close()
                try:
                    self._source = self._build_source(self._config)
                except MissingVideoFileError as exc:
                    self._handle_degraded_error(
                        exc, switch_detector=False, switch_source=True
                    )

            status = self._build_status_locked()

        if was_running:
            return await self.start()
        return status

    async def save_uploaded_video(
        self, filename: str, content: bytes
    ) -> Path:
        """Persist an uploaded video file under data/uploads and configure video_file mode."""
        safe_name = Path(filename).name or "uploaded_traffic.mp4"
        self._upload_dir.mkdir(parents=True, exist_ok=True)
        target = self._upload_dir / safe_name

        await asyncio.to_thread(target.write_bytes, content)
        await self.update_config(
            VisionConfigUpdate(source_type="video_file", video_path=str(target))
        )
        return target

    async def process_once(self) -> FrameDetectionResult:
        """Execute one capture + detect + track + region estimate cycle off the event loop."""
        return await asyncio.to_thread(self._process_single_frame_sync)

    def _prepare_pipeline(self) -> None:
        """Initialize detector weights once and open capture source with safe fallback."""
        try:
            self._detector.load()
        except MissingModelWeightsError as exc:
            self._handle_degraded_error(
                exc,
                switch_detector=True,
                switch_source=False,
            )

        try:
            self._source.open()
        except (MissingCameraError, MissingVideoFileError) as exc:
            self._handle_degraded_error(
                exc,
                switch_detector=False,
                switch_source=True,
            )

    def _worker_loop(self) -> None:
        """Background thread loop capturing and processing frames."""
        while not self._stop_event.is_set():
            self._process_single_frame_sync()
            self._stop_event.wait(0.1)

    def _process_single_frame_sync(self) -> FrameDetectionResult:
        """Capture, resize, infer on interval, track, assign 4 roads, and annotate."""
        with self._state_lock:
            config = self._config
            calibration = self._calibration

        try:
            raw_frame = self._source.read_frame()
        except (MissingCameraError, MissingVideoFileError) as exc:
            self._handle_degraded_error(exc, switch_detector=False, switch_source=True)
            raw_frame = self._source.read_frame()

        resized = resize_frame(raw_frame, config.resize_width, config.resize_height)

        with self._state_lock:
            self._frame_counter += 1
            frame_id = self._frame_counter
            should_infer = (
                frame_id == 1
                or (frame_id % config.inference_interval_frames == 0)
            )
            cached_detections = list(self._last_detections)

        inference_ms = 0.0
        if should_infer:
            started = time.perf_counter()
            try:
                if not self._detector.is_loaded:
                    self._detector.load()
                raw_detections = self._detector.detect(
                    resized, confidence_threshold=config.confidence_threshold
                )
            except (MissingModelWeightsError, ModelInferenceError, VisionError) as exc:
                self._handle_degraded_error(exc, switch_detector=True, switch_source=False)
                raw_detections = self._detector.detect(
                    resized, confidence_threshold=config.confidence_threshold
                )
            except Exception as exc:  # noqa: BLE001
                wrapped = ModelInferenceError(f"Unexpected inference error: {exc}")
                self._handle_degraded_error(
                    wrapped, switch_detector=True, switch_source=False
                )
                raw_detections = self._detector.detect(
                    resized, confidence_threshold=config.confidence_threshold
                )
            inference_ms = round((time.perf_counter() - started) * 1000.0, 2)
        else:
            raw_detections = cached_detections

        # Track objects, assign to 4 polygons via bottom-center anchor, smooth counts
        with self._state_lock:
            tracked_detections, road_metrics = self._estimator.process_frame(
                raw_detections,
                self._tracker,
                calibration,
                config.resize_width,
                config.resize_height,
            )
            self._last_frame_monotonic = self._clock()

        counts: dict[DetectedVehicleClass, int] = {
            "car": 0,
            "motorcycle": 0,
            "bus": 0,
            "truck": 0,
        }
        for det in tracked_detections:
            counts[det.vehicle_class] += 1

        banner = (
            f"TRAFFICMIND AI | {config.source_type.upper()} | "
            f"{self._detector.backend_name.upper()}"
        )
        annotated = draw_detections(
            resized,
            tracked_detections,
            banner_text=banner,
            calibration=calibration,
        )
        preview_bytes = encode_preview_jpeg(annotated)
        media_type = (
            "image/svg+xml"
            if preview_bytes.lstrip().startswith(b"<svg")
            else "image/jpeg"
        )

        is_simulated = (
            config.source_type == "simulation"
            or self._detector.backend_name == "mock"
        )

        result = FrameDetectionResult(
            frame_id=frame_id,
            timestamp_utc=_utc_now(),
            source_type=config.source_type,
            detector_backend=self._detector.backend_name,
            frame_width=config.resize_width,
            frame_height=config.resize_height,
            inference_ms=inference_ms,
            detections=tracked_detections,
            counts_by_class=counts,
            road_metrics=road_metrics,
            feed_stale=False,
            is_simulated=is_simulated,
        )

        with self._state_lock:
            self._last_detections = list(tracked_detections)
            self._latest_road_metrics = road_metrics
            self._latest_result = result
            self._latest_preview_bytes = preview_bytes
            self._latest_preview_media_type = media_type

        return result

    def _handle_degraded_error(
        self,
        exc: Exception,
        *,
        switch_detector: bool,
        switch_source: bool,
    ) -> None:
        """Record error and either re-raise or switch cleanly to safe fallback."""
        message = str(exc)
        logger.warning("Vision pipeline degraded: %s", message)

        if not self._fallback_on_error:
            with self._state_lock:
                self._last_error = message
                if message not in self._warnings:
                    self._warnings.append(message)
            raise exc

        with self._state_lock:
            self._last_error = message
            if message not in self._warnings:
                self._warnings.append(message)

            if switch_detector:
                self._detector = MockVehicleDetector()
                self._detector.load()
                self._config = self._config.model_copy(
                    update={"detector_backend": "mock"}
                )
            if switch_source:
                self._source.close()
                self._source = SimulatedFrameSource(
                    width=self._config.resize_width,
                    height=self._config.resize_height,
                )
                self._source.open()
                self._config = self._config.model_copy(
                    update={"source_type": "simulation"}
                )

    def _build_detector(self, config: VisionConfig) -> BaseVehicleDetector:
        if config.detector_backend == "yolov8n":
            return YOLOVehicleDetector(config.model_weights_path)
        return MockVehicleDetector()

    def _build_source(self, config: VisionConfig) -> BaseFrameSource:
        if config.source_type == "webcam":
            return WebcamFrameSource(config.camera_index)
        if config.source_type == "video_file":
            if not config.video_path:
                raise MissingVideoFileError(
                    "video_file mode selected but no video_path was configured."
                )
            return VideoFileFrameSource(config.video_path)
        return SimulatedFrameSource(
            width=config.resize_width,
            height=config.resize_height,
        )

    def _is_feed_stale_locked(self) -> tuple[bool, str]:
        if self._last_frame_monotonic is None:
            return True, "vision_stopped" if not self._running else "stale_feed"
        age = self._clock() - self._last_frame_monotonic
        if age > self._calibration.stale_feed_threshold_seconds:
            return True, "stale_feed"
        return False, "ok"

    def _build_status_locked(self) -> VisionStatusResponse:
        is_stale, stale_reason = self._is_feed_stale_locked()
        road_metrics = self._estimator.mark_unavailable_if_stale(
            self._calibration,
            self._latest_road_metrics,
            is_stale=is_stale,
            reason=stale_reason,
        )

        if self._warnings or self._last_error:
            status = "degraded"
        elif self._running and is_stale and stale_reason == "stale_feed":
            status = "degraded"
        elif self._running:
            status = "ok"
        else:
            status = "standby"

        return VisionStatusResponse(
            running=self._running,
            status=status,
            model_loaded=self._detector.is_loaded,
            preview_available=len(self._latest_preview_bytes) > 0,
            last_error=self._last_error,
            warnings=list(self._warnings),
            config=self._config,
            calibration=self._calibration,
            road_metrics=road_metrics,
            latest_result=self._latest_result,
        )
