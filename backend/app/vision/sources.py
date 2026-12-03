"""Frame source abstractions for webcam, local/uploaded video, and simulation mode."""

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any

from app.vision.annotator import FallbackFrame
from app.vision.exceptions import MissingCameraError, MissingVideoFileError


class BaseFrameSource(ABC):
    """Abstract video frame source."""

    @abstractmethod
    def open(self) -> None:
        """Initialize the video capture source."""

    @abstractmethod
    def read_frame(self) -> Any:
        """Read and return the next raw frame."""

    @abstractmethod
    def close(self) -> None:
        """Release capture handles."""


class WebcamFrameSource(BaseFrameSource):
    """Captures frames from a local USB/built-in webcam using OpenCV."""

    def __init__(self, camera_index: int = 0) -> None:
        self._camera_index = camera_index
        self._cap: Any = None

    def open(self) -> None:
        try:
            import cv2  # type: ignore[import-not-found]
        except ImportError as exc:
            raise MissingCameraError(
                "OpenCV (cv2) is not installed; cannot open webcam."
            ) from exc

        cap = cv2.VideoCapture(self._camera_index)
        if not cap or not cap.isOpened():
            if cap:
                cap.release()
            raise MissingCameraError(
                f"Webcam at camera_index={self._camera_index} could not be opened."
            )
        self._cap = cap

    def read_frame(self) -> Any:
        if self._cap is None:
            self.open()
        ok, frame = self._cap.read()
        if not ok or frame is None:
            raise MissingCameraError(
                f"Failed reading frame from webcam index={self._camera_index}."
            )
        return frame

    def close(self) -> None:
        if self._cap is not None:
            self._cap.release()
            self._cap = None


class VideoFileFrameSource(BaseFrameSource):
    """Reads frames from a local or uploaded video file, looping continuously."""

    def __init__(self, video_path: str | Path, *, loop: bool = True) -> None:
        self._video_path = Path(video_path)
        self._loop = loop
        self._cap: Any = None

    def open(self) -> None:
        if not self._video_path.exists() or not self._video_path.is_file():
            raise MissingVideoFileError(
                f"Video file not found at '{self._video_path}'."
            )
        try:
            import cv2  # type: ignore[import-not-found]
        except ImportError as exc:
            raise MissingVideoFileError(
                "OpenCV (cv2) is not installed; cannot decode video file."
            ) from exc

        cap = cv2.VideoCapture(str(self._video_path))
        if not cap or not cap.isOpened():
            if cap:
                cap.release()
            raise MissingVideoFileError(
                f"Unable to open video file '{self._video_path}'."
            )
        self._cap = cap

    def read_frame(self) -> Any:
        if self._cap is None:
            self.open()
        ok, frame = self._cap.read()
        if not ok or frame is None:
            if self._loop:
                self._cap.set(1, 0)  # cv2.CAP_PROP_POS_FRAMES == 1
                ok, frame = self._cap.read()
            if not ok or frame is None:
                raise MissingVideoFileError(
                    f"Reached end of unreadable video '{self._video_path}'."
                )
        return frame

    def close(self) -> None:
        if self._cap is not None:
            self._cap.release()
            self._cap = None


class SimulatedFrameSource(BaseFrameSource):
    """Generates synthetic intersection frames without requiring a physical webcam."""

    def __init__(self, width: int = 640, height: int = 360) -> None:
        self._width = width
        self._height = height
        self._opened = False

    def open(self) -> None:
        self._opened = True

    def read_frame(self) -> Any:
        if not self._opened:
            self.open()

        try:
            import numpy as np  # type: ignore[import-not-found]
            import cv2  # type: ignore[import-not-found]
        except ImportError:
            return FallbackFrame(
                width=self._width,
                height=self._height,
                label="TRAFFICMIND AI — SIMULATED CAMERA FRAME",
            )

        canvas = np.zeros((self._height, self._width, 3), dtype=np.uint8)
        canvas[:, :] = (24, 15, 10)  # Dark navy BGR
        cv2.line(
            canvas,
            (self._width // 2, 0),
            (self._width // 2, self._height),
            (60, 48, 30),
            2,
        )
        cv2.line(
            canvas,
            (0, self._height // 2),
            (self._width, self._height // 2),
            (60, 48, 30),
            2,
        )
        return canvas

    def close(self) -> None:
        self._opened = False
