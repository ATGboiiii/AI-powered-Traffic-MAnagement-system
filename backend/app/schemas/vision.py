"""Typed Pydantic schemas for the TRAFFICMIND AI computer vision pipeline."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.schemas.traffic import RoadId

DetectedVehicleClass = Literal["car", "motorcycle", "bus", "truck"]
VisionSourceType = Literal["simulation", "webcam", "video_file"]
DetectorBackendType = Literal["mock", "yolov8n"]


class Point2D(BaseModel):
    """2D pixel coordinate inside a video frame."""

    model_config = ConfigDict(extra="forbid")

    x: float = Field(ge=0.0, description="Horizontal X coordinate in pixels.")
    y: float = Field(ge=0.0, description="Vertical Y coordinate in pixels.")


class RoadPolygonConfig(BaseModel):
    """Calibration polygon and optional stop/crossing line for one road approach."""

    model_config = ConfigDict(extra="forbid")

    road_id: RoadId = Field(description="Intersection approach identifier.")
    calibrated: bool = Field(
        default=False,
        description="True once a valid >=3 vertex polygon is configured.",
    )
    polygon: list[Point2D] = Field(
        default_factory=list,
        description="Ordered polygon vertices defining the approach region.",
    )
    counting_line: list[Point2D] = Field(
        default_factory=list,
        description="Optional 2-point stop/counting line segment [start, end].",
    )
    queue_length_meters_ref: float = Field(
        default=30.0,
        gt=0.0,
        description="Reference physical road length covered by this polygon.",
    )

    @model_validator(mode="after")
    def validate_geometry(self) -> "RoadPolygonConfig":
        """Enforce valid polygon vertex counts when calibrated and 0/2 points on counting line."""
        if self.calibrated and len(self.polygon) < 3:
            raise ValueError(
                f"Calibrated region for {self.road_id.value} requires at least 3 vertices."
            )
        if len(self.counting_line) not in (0, 2):
            raise ValueError(
                f"counting_line for {self.road_id.value} must have either 0 or 2 points."
            )
        return self


class IntersectionCalibration(BaseModel):
    """Four-road polygon calibration and estimation settings."""

    model_config = ConfigDict(extra="forbid")

    frame_width: int = Field(default=640, ge=160, le=1920)
    frame_height: int = Field(default=360, ge=120, le=1080)
    assignment_rule: Literal["bottom_center"] = Field(
        default="bottom_center",
        description="Documented bounding-box anchor rule used to assign vehicles to polygons.",
    )
    rolling_window_size: int = Field(
        default=5,
        ge=1,
        le=30,
        description="Number of recent frames averaged for count smoothing.",
    )
    stale_feed_threshold_seconds: float = Field(
        default=3.0,
        ge=0.5,
        le=60.0,
        description="Maximum age before camera feed metrics are marked unavailable.",
    )
    regions: dict[RoadId, RoadPolygonConfig] = Field(
        description="Polygon calibration keyed by north, east, south, and west."
    )

    @model_validator(mode="after")
    def validate_all_four_roads(self) -> "IntersectionCalibration":
        """Ensure calibration covers all four approaches."""
        expected = {RoadId.NORTH, RoadId.EAST, RoadId.SOUTH, RoadId.WEST}
        if set(self.regions.keys()) != expected:
            raise ValueError("Calibration regions must contain north, east, south, and west.")
        return self


class CalibrationUpdateRequest(BaseModel):
    """Partial or full calibration update request."""

    model_config = ConfigDict(extra="forbid")

    frame_width: int | None = Field(default=None, ge=160, le=1920)
    frame_height: int | None = Field(default=None, ge=120, le=1080)
    rolling_window_size: int | None = Field(default=None, ge=1, le=30)
    stale_feed_threshold_seconds: float | None = Field(default=None, ge=0.5, le=60.0)
    regions: dict[RoadId, RoadPolygonConfig] | None = None


class BoundingBox(BaseModel):
    """Axis-aligned pixel bounding box [x1, y1, x2, y2]."""

    model_config = ConfigDict(extra="forbid")

    x1: float = Field(ge=0.0, description="Left X coordinate in pixels.")
    y1: float = Field(ge=0.0, description="Top Y coordinate in pixels.")
    x2: float = Field(ge=0.0, description="Right X coordinate in pixels.")
    y2: float = Field(ge=0.0, description="Bottom Y coordinate in pixels.")


class VehicleDetection(BaseModel):
    """Single detected vehicle with class, confidence, bounding box, tracking, and timestamp."""

    model_config = ConfigDict(extra="forbid")

    vehicle_class: DetectedVehicleClass = Field(
        description="Normalized vehicle class (car, motorcycle, bus, truck)."
    )
    confidence: float = Field(
        ge=0.0,
        le=1.0,
        description="Detection confidence score in [0.0, 1.0].",
    )
    bbox: BoundingBox = Field(description="Bounding box in frame pixel coordinates.")
    timestamp_utc: str = Field(description="UTC ISO-8601 detection timestamp.")
    track_id: int | None = Field(
        default=None,
        ge=1,
        description="Persistent object tracker identifier across frames.",
    )
    assigned_road: RoadId | None = Field(
        default=None,
        description="Approach road assigned by the bottom-center polygon rule.",
    )


class RoadVisionMetrics(BaseModel):
    """Per-approach computer vision count, queue, class breakdown, and availability."""

    model_config = ConfigDict(extra="forbid")

    road_id: RoadId
    status: Literal["available", "unavailable"] = Field(
        description="Metrics availability; unavailable when uncalibrated or feed is stale."
    )
    unavailable_reason: Literal[
        "not_calibrated", "stale_feed", "vision_stopped", "error"
    ] | None = Field(
        default=None,
        description="Reason metrics are unavailable (None when available).",
    )
    is_calibrated: bool = Field(
        description="Whether this approach has a valid >=3 vertex polygon."
    )
    vehicle_count: int | None = Field(
        default=None,
        ge=0,
        description="Unique tracked vehicles currently in polygon (None if unavailable).",
    )
    smoothed_vehicle_count: float | None = Field(
        default=None,
        ge=0.0,
        description="Rolling-window smoothed vehicle count (None if unavailable).",
    )
    queue_length: int | None = Field(
        default=None,
        ge=0,
        description="Estimated queued vehicles on approach (None if unavailable).",
    )
    estimated_queue_meters: float | None = Field(
        default=None,
        ge=0.0,
        description="Estimated physical queue length in meters (None if unavailable).",
    )
    class_counts: dict[DetectedVehicleClass, int] | None = Field(
        default=None,
        description="Per-class vehicle counts on this approach (None if unavailable).",
    )
    crossing_count: int | None = Field(
        default=None,
        ge=0,
        description="Deduplicated vehicles counted crossing this approach line (None if unavailable).",
    )
    active_track_ids: list[int] = Field(
        default_factory=list,
        description="Active tracker IDs currently inside this approach polygon.",
    )


class FrameDetectionResult(BaseModel):
    """Complete detection output for one processed video or simulated frame."""

    model_config = ConfigDict(extra="forbid")

    frame_id: int = Field(ge=0, description="Monotonic processed frame counter.")
    timestamp_utc: str = Field(description="UTC ISO-8601 capture timestamp.")
    source_type: VisionSourceType = Field(description="Active video input source.")
    detector_backend: DetectorBackendType = Field(
        description="Detector implementation that produced these detections."
    )
    frame_width: int = Field(ge=1, description="Resized frame width in pixels.")
    frame_height: int = Field(ge=1, description="Resized frame height in pixels.")
    inference_ms: float = Field(
        ge=0.0,
        description="Detector inference duration in milliseconds.",
    )
    detections: list[VehicleDetection] = Field(
        default_factory=list,
        description="Detected vehicles passing confidence and class filters.",
    )
    counts_by_class: dict[DetectedVehicleClass, int] = Field(
        default_factory=lambda: {
            "car": 0,
            "motorcycle": 0,
            "bus": 0,
            "truck": 0,
        },
        description="Per-class vehicle totals for this frame.",
    )
    road_metrics: dict[RoadId, RoadVisionMetrics] = Field(
        default_factory=dict,
        description="Per-road region metrics keyed by north, east, south, west.",
    )
    feed_stale: bool = Field(
        default=False,
        description="True when feed timestamps exceed stale_feed_threshold_seconds.",
    )
    is_simulated: bool = Field(
        default=False,
        description="True when detections come from mock/simulation mode.",
    )


class VisionConfig(BaseModel):
    """Runtime-configurable computer vision pipeline parameters."""

    model_config = ConfigDict(extra="forbid")

    source_type: VisionSourceType = Field(default="simulation")
    detector_backend: DetectorBackendType = Field(default="mock")
    camera_index: int = Field(default=0, ge=0, le=16)
    video_path: str | None = Field(default=None)
    model_weights_path: str = Field(default="ml/models/yolov8n.pt")
    confidence_threshold: float = Field(default=0.35, ge=0.05, le=0.95)
    resize_width: int = Field(default=640, ge=160, le=1920)
    resize_height: int = Field(default=360, ge=120, le=1080)
    inference_interval_frames: int = Field(
        default=2,
        ge=1,
        le=30,
        description="Run detector inference every N captured frames.",
    )


class VisionConfigUpdate(BaseModel):
    """Partial update payload for runtime vision configuration."""

    model_config = ConfigDict(extra="forbid")

    source_type: VisionSourceType | None = None
    detector_backend: DetectorBackendType | None = None
    camera_index: int | None = Field(default=None, ge=0, le=16)
    video_path: str | None = None
    model_weights_path: str | None = None
    confidence_threshold: float | None = Field(default=None, ge=0.05, le=0.95)
    resize_width: int | None = Field(default=None, ge=160, le=1920)
    resize_height: int | None = Field(default=None, ge=120, le=1080)
    inference_interval_frames: int | None = Field(default=None, ge=1, le=30)


class VisionStatusResponse(BaseModel):
    """Current vision pipeline status, latest detections, calibration, and road metrics."""

    model_config = ConfigDict(extra="forbid")

    running: bool
    status: Literal["ok", "standby", "degraded"]
    model_loaded: bool
    preview_available: bool
    last_error: str | None = None
    warnings: list[str] = Field(default_factory=list)
    config: VisionConfig
    calibration: IntersectionCalibration | None = None
    road_metrics: dict[RoadId, RoadVisionMetrics] = Field(default_factory=dict)
    latest_result: FrameDetectionResult | None = None
