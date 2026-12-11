"""Application settings loaded from environment variables."""

from functools import lru_cache
from pathlib import Path
from typing import List
from urllib.parse import quote_plus

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_ENV_FILE = Path(__file__).resolve().parents[3] / ".env"


class Settings(BaseSettings):
    """Central configuration for PlacementOps backend."""

    model_config = SettingsConfigDict(
        env_file=(str(ROOT_ENV_FILE), ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Application
    APP_NAME: str = "PlacementOps"
    APP_VERSION: str = "0.1.0"
    APP_ENV: str = "development"
    APP_DEBUG: bool = True
    API_V1_PREFIX: str = "/api/v1"
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"

    # Database (MySQL)
    MYSQL_HOST: str = "localhost"
    MYSQL_PORT: int = 3306
    MYSQL_USER: str = "placementops_user"
    MYSQL_PASSWORD: str = ""
    MYSQL_DATABASE: str = "placementops_db"
    DATABASE_URL: str | None = None

    # Authentication (JWT & RBAC)
    JWT_SECRET_KEY: str = "dev-only-override-in-env-32-bytes-min"
    JWT_ALGORITHM: str = "HS256"
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = 60

    # AI / LLM Provider
    LLM_PROVIDER: str = "gemini"
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-2.5-flash"
    LLM_TIMEOUT_SECONDS: int = 30
    LLM_MAX_RETRIES: int = 2

    # Background Scheduler
    SCHEDULER_ENABLED: bool = True
    DEADLINE_CHECK_INTERVAL_MINUTES: int = 15

    # External Integrations (TEST_MODE | LIVE_DEMO_MODE)
    INTEGRATION_MODE: str = "TEST_MODE"
    GOOGLE_OAUTH_TOKEN_FILE: str = ""
    GOOGLE_SHEETS_SPREADSHEET_ID: str = ""
    GOOGLE_CALENDAR_ID: str = "primary"
    LIVE_RECIPIENT_ALLOWLIST: str = ""
    INTEGRATION_TIMEOUT_SECONDS: int = 15
    INTEGRATION_MAX_RETRIES: int = 2

    @property
    def live_recipient_allowlist_set(self) -> set[str]:
        """Return normalized set of allowlisted test recipient emails for LIVE_DEMO_MODE."""
        return {
            addr.strip().lower()
            for addr in self.LIVE_RECIPIENT_ALLOWLIST.split(",")
            if addr.strip()
        }

    @field_validator("CORS_ORIGINS")
    @classmethod
    def normalize_cors(cls, value: str) -> str:
        return value.strip()

    @property
    def cors_origin_list(self) -> List[str]:
        """Return parsed list of allowed CORS origins."""
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]

    @property
    def effective_database_url(self) -> str:
        """Return explicit DATABASE_URL or build a MySQL PyMySQL connection URL."""
        if self.DATABASE_URL:
            return self.DATABASE_URL
        user = quote_plus(self.MYSQL_USER)
        password = quote_plus(self.MYSQL_PASSWORD)
        return (
            f"mysql+pymysql://{user}:{password}"
            f"@{self.MYSQL_HOST}:{self.MYSQL_PORT}/{self.MYSQL_DATABASE}"
        )


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
