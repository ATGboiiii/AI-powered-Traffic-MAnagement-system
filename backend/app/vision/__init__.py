"""Computer vision package exports for TRAFFICMIND AI."""

from app.vision.annotator import (
    FallbackFrame,
    draw_detections,
    encode_preview_jpeg,
    resize_frame,
)
from app.vision.calibration import (
    CalibrationStore,
    assign_detection_to_road,
    default_intersection_calibration,
    get_detection_anchor,
    point_in_polygon,
)
from app.vision.detector import (
    COCO_VEHICLE_CLASSES,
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

__all__ = [
    "BaseFrameSource",
    "BaseVehicleDetector",
    "COCO_VEHICLE_CLASSES",
    "CalibrationStore",
    "FallbackFrame",
    "MissingCameraError",
    "MissingModelWeightsError",
    "MissingVideoFileError",
    "ModelInferenceError",
    "MockVehicleDetector",
    "RoadRegionEstimator",
    "SimulatedFrameSource",
    "VehicleTracker",
    "VideoFileFrameSource",
    "VisionError",
    "WebcamFrameSource",
    "YOLOVehicleDetector",
    "assign_detection_to_road",
    "default_intersection_calibration",
    "draw_detections",
    "encode_preview_jpeg",
    "get_detection_anchor",
    "point_in_polygon",
    "resize_frame",
]
