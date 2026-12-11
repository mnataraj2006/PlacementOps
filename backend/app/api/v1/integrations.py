"""Integration status endpoint reporting connection readiness without exposing secrets."""

from fastapi import APIRouter

from app.core.config import get_settings
from app.services.integrations.calendar_adapter import CalendarAdapter
from app.services.integrations.gmail_adapter import GmailAdapter
from app.services.integrations.sheets_adapter import SheetsAdapter

router = APIRouter(prefix="/integrations", tags=["integrations"])


@router.get("/status")
def get_integrations_status() -> dict:
    """Return sanitized configuration & readiness status for Gmail, Sheets, and Calendar."""
    settings = get_settings()
    gmail = GmailAdapter(settings).status_summary()
    sheets = SheetsAdapter(settings).status_summary()
    calendar = CalendarAdapter(settings).status_summary()

    return {
        "integration_mode": gmail["mode"],
        "live_ready": all(x["configured"] for x in (gmail, sheets, calendar)),
        "recipient_allowlist_configured": len(settings.live_recipient_allowlist_set) > 0,
        "allowlist_count": len(settings.live_recipient_allowlist_set),
        "adapters": [gmail, sheets, calendar],
    }
