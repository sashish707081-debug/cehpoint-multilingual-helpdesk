from pathlib import Path
from typing import Optional

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_SQLITE_PATH = PROJECT_ROOT / "data" / "helpdesk.db"


class Settings(BaseSettings):
    """Application settings loaded from environment variables or .env."""

    model_config = SettingsConfigDict(
        env_file=(PROJECT_ROOT / ".env", Path(".env")),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Cehpoint Multilingual Helpdesk"
    app_version: str = "0.4.0"
    environment: str = "development"

    database_url: str = f"sqlite:///{DEFAULT_SQLITE_PATH.as_posix()}"

    jwt_secret_key: str = Field(
        default="change-me-in-production-cehpoint-helpdesk-secret",
        validation_alias=AliasChoices("JWT_SECRET_KEY", "JWT_SECRET"),
    )
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 480

    public_rate_limit: str = "20/minute"
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000"
    auto_create_tables: bool = True

    gemini_api_key: Optional[str] = None
    gemini_model: str = "gemini-flash-latest"

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


settings = Settings()
