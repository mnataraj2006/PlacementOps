"""Health check response schema."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel


class HealthCheckResponse(BaseModel):
    """Structured health check payload for backend and dependencies."""

    status: Literal["healthy", "degraded"]
    app_name: str
    version: str
    environment: str
    timestamp: datetime
    database: Literal["connected", "disconnected"]
    database_error: str | None = None
    scheduler_running: bool
    llm_provider: str
    llm_configured: bool
