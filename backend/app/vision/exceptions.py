"""Custom exceptions for the TRAFFICMIND AI computer vision subsystem."""


class VisionError(Exception):
    """Base exception for computer vision capture, model loading, and inference."""


class MissingCameraError(VisionError):
    """Raised when the configured webcam or capture device cannot be opened."""


class MissingVideoFileError(VisionError):
    """Raised when a configured or uploaded local video file does not exist or cannot open."""


class MissingModelWeightsError(VisionError):
    """Raised when YOLO model weights or required CV libraries are unavailable."""


class ModelInferenceError(VisionError):
    """Raised when frame preprocessing or model inference fails."""
