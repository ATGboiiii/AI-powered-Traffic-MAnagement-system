"""Application configuration for TRAFFICMIND AI backend."""

from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Typed runtime settings loaded from environment variables or .env file."""

    app_name: str = Field(default="TRAFFICMIND AI")
    app_version: str = Field(default="0.1.0")
    app_env: Literal["development", "staging", "production", "test"] = Field(
        default="development"
    )
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = Field(default="INFO")
    host: str = Field(default="127.0.0.1")
    port: int = Field(default=8000, ge=1, le=65535)
    cors_origins: str = Field(
        default="http://localhost:5173,http://127.0.0.1:5173"
    )
    operation_mode: Literal["simulation", "camera", "hybrid"] = Field(
        default="simulation"
    )
    simulation_mode: bool = Field(default=True)
    simulation_tick_seconds: float = Field(default=1.0, ge=0.1, le=10.0)
    simulation_seed: int = Field(default=42, ge=0)
    auto_start_simulation: bool = Field(default=False)
    vision_source: Literal["simulation", "webcam", "video_file"] = Field(
        default="simulation"
    )
    vision_detector: Literal["mock", "yolov8n"] = Field(default="mock")
    vision_camera_index: int = Field(default=0, ge=0, le=16)
    vision_model_path: str = Field(default="ml/models/yolov8n.pt")
    vision_confidence_threshold: float = Field(default=0.35, ge=0.05, le=0.95)
    vision_resize_width: int = Field(default=640, ge=160, le=1920)
    vision_resize_height: int = Field(default=360, ge=120, le=1080)
    vision_inference_interval_frames: int = Field(default=2, ge=1, le=30)
    vision_upload_dir: str = Field(default="data/uploads")
    vision_calibration_path: str = Field(default="data/road_calibration.json")
    vision_stale_threshold_seconds: float = Field(default=3.0, ge=0.5, le=60.0)
    database_url: str = Field(default="sqlite:///./trafficmind.db")

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origins_list(self) -> list[str]:
        """Return parsed CORS origin list with surrounding whitespace stripped."""
        return [
            origin.strip()
            for origin in self.cors_origins.split(",")
            if origin.strip()
        ]


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance."""
    return Settings()
