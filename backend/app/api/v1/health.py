"""Health check endpoint."""

from datetime import datetime, timezone

from fastapi import APIRouter

from app.core.config import get_settings
from app.db.session import check_db_connection
from app.scheduler.manager import scheduler_manager
from app.schemas.health import HealthCheckResponse
from app.services.llm import get_llm_provider

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthCheckResponse)
def health_check() -> HealthCheckResponse:
    """Report backend, database, scheduler, and LLM readiness."""
    settings = get_settings()
    db_ok, db_error = check_db_connection()
    llm_provider = get_llm_provider(settings)

    return HealthCheckResponse(
        status="healthy" if db_ok else "degraded",
        app_name=settings.APP_NAME,
        version=settings.APP_VERSION,
        environment=settings.APP_ENV,
        timestamp=datetime.now(timezone.utc),
        database="connected" if db_ok else "disconnected",
        database_error=db_error,
        scheduler_running=scheduler_manager.is_running,
        llm_provider=llm_provider.provider_name,
        llm_configured=llm_provider.is_configured(),
    )
