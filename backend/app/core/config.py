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
    auto_start_simulation: bool = Field(default=False)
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
