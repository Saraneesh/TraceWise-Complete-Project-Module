"""Application configuration using environment variables."""

from __future__ import annotations

from pathlib import Path
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    app_name: str = "TraceWise"
    api_prefix: str = "/api/v1"
    database_url: str = "sqlite:///./tracewise.db"
    upload_dir: Path = Path("uploads_storage")
    max_upload_bytes: int = 5 * 1024 * 1024  # 5 MB
    retention_days: int = 30
    rate_limit_per_minute: int = 120
    enforce_api_tokens: bool = False
    auth_secret: str = "tracewise-local-dev-secret-change-in-prod"
    cors_origins: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]
    openai_api_key: str | None = None
    openai_base_url: str = "https://api.openai.com/v1"
    openai_model: str = "gpt-4o-mini"
    repo_root: Path = Path(".")

    model_config = {"env_prefix": "TRACEWISE_", "extra": "ignore"}


settings = Settings()
settings.upload_dir.mkdir(parents=True, exist_ok=True)
