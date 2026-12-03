"""Vehicle detector interface, mock detector, and YOLOv8n implementation."""

from abc import ABC, abstractmethod
from datetime import datetime, timezone
from pathlib import Path
import random
from typing import Any

from app.schemas.vision import (
    BoundingBox,
    DetectedVehicleClass,
    DetectorBackendType,
    VehicleDetection,
)
from app.vision.exceptions import MissingModelWeightsError, ModelInferenceError

# Standard COCO dataset class IDs for the four supported vehicle categories.
COCO_VEHICLE_CLASSES: dict[int, DetectedVehicleClass] = {
    2: "car",
    3: "motorcycle",
    5: "bus",
    7: "truck",
}


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


class BaseVehicleDetector(ABC):
    """Abstract detector interface allowing real YOLO or mock detectors interchangeably."""

    @property
    @abstractmethod
    def backend_name(self) -> DetectorBackendType:
        """Identifier of the concrete detector backend."""

    @property
    @abstractmethod
    def is_loaded(self) -> bool:
        """Whether the underlying model weights are loaded in memory."""

    @abstractmethod
    def load(self) -> None:
        """Load model weights once into memory."""

    @abstractmethod
    def detect(
        self, frame: Any, confidence_threshold: float = 0.35
    ) -> list[VehicleDetection]:
        """Run detection on one frame and return filtered VehicleDetection items."""

    def unload(self) -> None:
        """Release model resources if applicable."""


class MockVehicleDetector(BaseVehicleDetector):
    """Deterministic mock detector for simulation mode and automated tests."""

    def __init__(
        self,
        *,
        seed: int = 42,
        preset_detections: list[VehicleDetection] | None = None,
        fail_on_detect: bool = False,
    ) -> None:
        self._rng = random.Random(seed)
        self._preset_detections = preset_detections
        self._fail_on_detect = fail_on_detect
        self._loaded = False

    @property
    def backend_name(self) -> DetectorBackendType:
        return "mock"

    @property
    def is_loaded(self) -> bool:
        return self._loaded

    def load(self) -> None:
        self._loaded = True

    def unload(self) -> None:
        self._loaded = False

    def detect(
        self, frame: Any, confidence_threshold: float = 0.35
    ) -> list[VehicleDetection]:
        if not self._loaded:
            self.load()
        if self._fail_on_detect:
            raise ModelInferenceError("Simulated detector inference failure.")

        now = _utc_now()
        if self._preset_detections is not None:
            return [
                det.model_copy(update={"timestamp_utc": now})
                for det in self._preset_detections
                if det.confidence >= confidence_threshold
            ]

        width = getattr(frame, "shape", (360, 640, 3))[1] if hasattr(frame, "shape") else 640
        height = getattr(frame, "shape", (360, 640, 3))[0] if hasattr(frame, "shape") else 360

        sample_specs: list[tuple[DetectedVehicleClass, float, tuple[float, float, float, float]]] = [
            ("car", 0.91, (0.18, 0.42, 0.30, 0.58)),
            ("motorcycle", 0.78, (0.34, 0.48, 0.41, 0.59)),
            ("bus", 0.86, (0.52, 0.30, 0.69, 0.55)),
            ("truck", 0.72, (0.72, 0.38, 0.88, 0.60)),
            ("car", 0.28, (0.10, 0.20, 0.19, 0.32)),
        ]

        detections: list[VehicleDetection] = []
        for vclass, base_conf, (nx1, ny1, nx2, ny2) in sample_specs:
            jitter = self._rng.uniform(-0.04, 0.04)
            conf = round(max(0.05, min(0.99, base_conf + jitter)), 2)
            if conf < confidence_threshold:
                continue
            dx = self._rng.uniform(-8.0, 8.0)
            detections.append(
                VehicleDetection(
                    vehicle_class=vclass,
                    confidence=conf,
                    bbox=BoundingBox(
                        x1=round(max(0.0, nx1 * width + dx), 1),
                        y1=round(max(0.0, ny1 * height), 1),
                        x2=round(min(float(width), nx2 * width + dx), 1),
                        y2=round(min(float(height), ny2 * height), 1),
                    ),
                    timestamp_utc=now,
                )
            )

        return detections


class YOLOVehicleDetector(BaseVehicleDetector):
    """Pretrained Ultralytics YOLOv8n vehicle detector loaded once per lifecycle."""

    def __init__(
        self,
        weights_path: str | Path = "ml/models/yolov8n.pt",
        *,
        allow_auto_download: bool = False,
    ) -> None:
        self._weights_path = Path(weights_path)
        self._allow_auto_download = allow_auto_download
        self._model: Any = None

    @property
    def backend_name(self) -> DetectorBackendType:
        return "yolov8n"

    @property
    def is_loaded(self) -> bool:
        return self._model is not None

    def load(self) -> None:
        if self._model is not None:
            return

        if not self._allow_auto_download and not self._weights_path.exists():
            raise MissingModelWeightsError(
                f"YOLO model weights not found at '{self._weights_path}'. "
                "Place yolov8n.pt at the configured path or switch to mock/simulation mode."
            )

        try:
            from ultralytics import YOLO  # type: ignore[import-not-found]
        except ImportError as exc:
            raise MissingModelWeightsError(
                "The 'ultralytics' package is not installed in the active environment."
            ) from exc

        try:
            self._model = YOLO(str(self._weights_path))
        except Exception as exc:  # noqa: BLE001
            self._model = None
            raise MissingModelWeightsError(
                f"Failed to load YOLO weights '{self._weights_path}': {exc}"
            ) from exc

    def unload(self) -> None:
        self._model = None

    def detect(
        self, frame: Any, confidence_threshold: float = 0.35
    ) -> list[VehicleDetection]:
        if self._model is None:
            self.load()

        now = _utc_now()
        try:
            results = self._model.predict(
                source=frame,
                conf=confidence_threshold,
                classes=list(COCO_VEHICLE_CLASSES.keys()),
                verbose=False,
            )
        except Exception as exc:  # noqa: BLE001
            raise ModelInferenceError(f"YOLO inference failed: {exc}") from exc

        detections: list[VehicleDetection] = []
        if not results:
            return detections

        boxes = getattr(results[0], "boxes", None)
        if boxes is None:
            return detections

        xyxy_list = boxes.xyxy.tolist()
        cls_list = boxes.cls.tolist()
        conf_list = boxes.conf.tolist()

        for coords, cls_id, conf in zip(xyxy_list, cls_list, conf_list):
            vehicle_class = COCO_VEHICLE_CLASSES.get(int(cls_id))
            if vehicle_class is None or float(conf) < confidence_threshold:
                continue
            x1, y1, x2, y2 = (max(0.0, float(v)) for v in coords[:4])
            detections.append(
                VehicleDetection(
                    vehicle_class=vehicle_class,
                    confidence=round(float(conf), 3),
                    bbox=BoundingBox(x1=x1, y1=y1, x2=x2, y2=y2),
                    timestamp_utc=now,
                )
            )

        return detections
