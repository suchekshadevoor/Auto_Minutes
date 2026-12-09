from functools import lru_cache
from pathlib import Path
from typing import Any
from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """Application settings loaded from environment variables and .env file."""

    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "AUTO_MINUTES API"
    app_version: str = "2.0.0"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-4-hydrogen"
    gemini_transcription_model: str = "gemini-4-hydrogen"
    gemini_embedding_model: str = "gemini-embedding-001"
    gemini_tts_model: str = "gemini-3.8-flash-tts"
    gemini_timeout_seconds: float = 120.0

    database_url: str = f"sqlite:///{(BASE_DIR / 'autominutes.db').as_posix()}"
    storage_dir: str = str(BASE_DIR / "storage")

    jwt_secret_key: str = "dev-autominutes-change-this-secret-in-production-9f8e7d6c"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60 * 24 * 7

    allowed_origins: list[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:4173",
        "http://127.0.0.1:4173",
    ]
    max_upload_size_mb: int = 200
    max_transcript_chars: int = 400_000
    chunk_char_limit: int = 45_000
    rate_limit_requests_per_minute: int = 180
    log_level: str = "INFO"

    @field_validator("allowed_origins", mode="before")
    @classmethod
    def _parse_allowed_origins(cls, value: Any) -> list[str]:
        if isinstance(value, str):
            return [origin.strip() for origin in value.split(",") if origin.strip()]
        return value

    @property
    def storage_path(self) -> Path:
        path = Path(self.storage_dir)
        path.mkdir(parents=True, exist_ok=True)
        return path

    @property
    def uploads_path(self) -> Path:
        path = self.storage_path / "uploads"
        path.mkdir(parents=True, exist_ok=True)
        return path

    @property
    def outputs_path(self) -> Path:
        path = self.storage_path / "outputs"
        path.mkdir(parents=True, exist_ok=True)
        return path

    @property
    def temp_path(self) -> Path:
        path = self.storage_path / "tmp"
        path.mkdir(parents=True, exist_ok=True)
        return path


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
