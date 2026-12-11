"""APScheduler lifecycle manager for background workflow monitoring."""

import logging

from apscheduler.schedulers.background import BackgroundScheduler

from app.core.config import get_settings

logger = logging.getLogger(__name__)


class SchedulerManager:
    """Manages the APScheduler instance cleanly with FastAPI lifespan."""

    def __init__(self) -> None:
        self._scheduler = BackgroundScheduler(timezone="UTC")

    @property
    def is_running(self) -> bool:
        """Return True if the background scheduler is active."""
        return bool(self._scheduler.running)

    def start(self) -> None:
        """Start the background scheduler if enabled in settings."""
        settings = get_settings()
        if not settings.SCHEDULER_ENABLED:
            logger.info("Background scheduler is disabled via configuration.")
            return
        if not self._scheduler.running:
            self._scheduler.start()
            logger.info("Background scheduler started.")

    def shutdown(self) -> None:
        """Gracefully shut down the background scheduler."""
        if self._scheduler.running:
            self._scheduler.shutdown(wait=False)
            logger.info("Background scheduler stopped.")


scheduler_manager = SchedulerManager()
