"""Google Calendar API adapter with TEST_MODE, LIVE_DEMO_MODE, and duplicate event prevention."""

from dataclasses import dataclass
import os
from typing import Any

import httpx

from app.core.config import Settings, get_settings
from app.services.integrations.base import (
    IntegrationError,
    IntegrationErrorCategory,
    IntegrationMode,
    classify_http_error,
    execute_with_resilience,
    load_oauth_credentials,
)

CALENDAR_REQUIRED_SCOPES = ["https://www.googleapis.com/auth/calendar.events"]


@dataclass(frozen=True)
class CalendarEventResult:
    """Verified outcome of a Google Calendar event creation."""

    calendar_event_id: str
    mode: str
    simulated: bool
    verified: bool
    duplicate_prevented: bool = False


class CalendarAdapter:
    """Resilient Google Calendar API v3 adapter."""

    def __init__(
        self,
        settings: Settings | None = None,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        self._settings = settings or get_settings()
        self._http_client = http_client

    @property
    def mode(self) -> IntegrationMode:
        return (
            IntegrationMode.LIVE_DEMO_MODE
            if self._settings.INTEGRATION_MODE.upper() == IntegrationMode.LIVE_DEMO_MODE.value
            else IntegrationMode.TEST_MODE
        )

    def status_summary(self) -> dict[str, Any]:
        token_exists = bool(
            self._settings.GOOGLE_OAUTH_TOKEN_FILE
            and os.path.exists(self._settings.GOOGLE_OAUTH_TOKEN_FILE)
        )
        return {
            "adapter": "google_calendar",
            "mode": self.mode.value,
            "credentials_present": token_exists,
            "calendar_id": self._settings.GOOGLE_CALENDAR_ID,
            "configured": self.mode == IntegrationMode.TEST_MODE or token_exists,
            "required_scopes": CALENDAR_REQUIRED_SCOPES,
        }

    async def create_or_update_event(
        self,
        *,
        event_key: str,
        summary: str,
        start_iso: str,
        end_iso: str,
        description: str,
        existing_event_id: str | None = None,
    ) -> CalendarEventResult:
        """Create a recruitment or deadline event while preventing duplicates."""
        if self.mode == IntegrationMode.TEST_MODE:
            evt_id = existing_event_id or f"test-evt-{event_key}"
            return CalendarEventResult(
                calendar_event_id=evt_id,
                mode="test_mode",
                simulated=True,
                verified=True,
                duplicate_prevented=bool(existing_event_id),
            )

        creds = load_oauth_credentials(
            self._settings.GOOGLE_OAUTH_TOKEN_FILE,
            required_scopes=CALENDAR_REQUIRED_SCOPES,
        )
        calendar_id = self._settings.GOOGLE_CALENDAR_ID or "primary"

        async def _op() -> CalendarEventResult:
            async with self._get_client() as client:
                # Duplicate prevention: search by event_key
                search_resp = await client.get(
                    f"https://www.googleapis.com/calendar/v3/calendars/{calendar_id}/events",
                    headers={"Authorization": f"Bearer {creds.access_token}"},
                    params={"q": event_key, "maxResults": 1},
                )
                if search_resp.status_code >= 400:
                    raise classify_http_error(search_resp.status_code, search_resp.text)
                items = search_resp.json().get("items") or []
                if items:
                    return CalendarEventResult(
                        calendar_event_id=str(items[0]["id"]),
                        mode="live_demo_mode",
                        simulated=False,
                        verified=True,
                        duplicate_prevented=True,
                    )

                create_resp = await client.post(
                    f"https://www.googleapis.com/calendar/v3/calendars/{calendar_id}/events",
                    headers={"Authorization": f"Bearer {creds.access_token}"},
                    json={
                        "summary": summary,
                        "description": f"{description}\n\n[PlacementOps-Key: {event_key}]",
                        "start": {"dateTime": start_iso},
                        "end": {"dateTime": end_iso},
                    },
                )
                if create_resp.status_code >= 400:
                    raise classify_http_error(create_resp.status_code, create_resp.text)
                evt_id = str(create_resp.json().get("id") or "")
                if not evt_id:
                    raise IntegrationError(
                        IntegrationErrorCategory.TRANSIENT,
                        "Google Calendar API did not return an event ID.",
                        retryable=True,
                    )
                return CalendarEventResult(
                    calendar_event_id=evt_id,
                    mode="live_demo_mode",
                    simulated=False,
                    verified=True,
                )

        return await execute_with_resilience(
            _op,
            timeout_seconds=self._settings.INTEGRATION_TIMEOUT_SECONDS,
            max_retries=self._settings.INTEGRATION_MAX_RETRIES,
        )

    def _get_client(self) -> httpx.AsyncClient:
        if self._http_client is not None:
            return self._http_client
        return httpx.AsyncClient(timeout=self._settings.INTEGRATION_TIMEOUT_SECONDS)
