"""Tests for Gmail, Google Sheets, and Google Calendar adapters, resilience, and safety gates."""

import json
from pathlib import Path

from fastapi.testclient import TestClient
import httpx
import pytest

from app.core.config import Settings
from app.main import app
from app.services.integrations.base import IntegrationError, IntegrationErrorCategory
from app.services.integrations.calendar_adapter import CALENDAR_REQUIRED_SCOPES, CalendarAdapter
from app.services.integrations.gmail_adapter import GMAIL_REQUIRED_SCOPES, GmailAdapter
from app.services.integrations.sheets_adapter import SHEETS_REQUIRED_SCOPES, SheetsAdapter


def _write_token(tmp_path: Path, scopes: list[str]) -> str:
    token_path = tmp_path / "oauth_token.json"
    token_path.write_text(
        json.dumps({"token": "ya29.synthetic-test-token", "scopes": scopes}),
        encoding="utf-8",
    )
    return str(token_path)


@pytest.mark.anyio
async def test_test_mode_explicitly_reports_simulated() -> None:
    """TEST_MODE adapters must explicitly report mode='test_mode' and simulated=True."""
    settings = Settings(INTEGRATION_MODE="TEST_MODE")
    gmail = GmailAdapter(settings)
    sheets = SheetsAdapter(settings)
    cal = CalendarAdapter(settings)

    g_res = await gmail.send_notification(
        recipient="test@synthetic.placementops.edu",
        subject="Test",
        body="Body",
        idempotency_key="k1",
    )
    assert g_res.mode == "test_mode"
    assert g_res.simulated is True

    # Duplicate key returns cached without re-sending
    g_dup = await gmail.send_notification(
        recipient="test@synthetic.placementops.edu",
        subject="Test",
        body="Body",
        idempotency_key="k1",
    )
    assert g_dup.duplicate_prevented is True

    s_res = await sheets.upsert_drive_summary(drive_code="DRV-1", row_values=["DRV-1"])
    assert s_res.mode == "test_mode"
    assert s_res.simulated is True

    c_res = await cal.create_or_update_event(
        event_key="DRV-1",
        summary="Drive",
        start_iso="2026-12-20T10:00:00Z",
        end_iso="2026-12-20T12:00:00Z",
        description="Desc",
    )
    assert c_res.mode == "test_mode"
    assert c_res.simulated is True


@pytest.mark.anyio
async def test_live_demo_mode_enforces_allowlist_and_credentials(tmp_path: Path) -> None:
    """LIVE_DEMO_MODE blocks missing allowlist, non-allowlisted recipients, and missing tokens."""
    # Empty allowlist -> CONFIG_ERROR
    s_no_allow = Settings(INTEGRATION_MODE="LIVE_DEMO_MODE", LIVE_RECIPIENT_ALLOWLIST="")
    with pytest.raises(IntegrationError) as exc1:
        await GmailAdapter(s_no_allow).send_notification(
            recipient="someone@example.com",
            subject="Subj",
            body="Body",
            idempotency_key="k2",
        )
    assert exc1.value.category == IntegrationErrorCategory.CONFIG_ERROR

    # Non-allowlisted recipient -> VALIDATION_ERROR
    s_allow = Settings(
        INTEGRATION_MODE="LIVE_DEMO_MODE",
        LIVE_RECIPIENT_ALLOWLIST="approved-test@example.com",
    )
    with pytest.raises(IntegrationError) as exc2:
        await GmailAdapter(s_allow).send_notification(
            recipient="outsider@example.com",
            subject="Subj",
            body="Body",
            idempotency_key="k3",
        )
    assert exc2.value.category == IntegrationErrorCategory.VALIDATION_ERROR

    # Allowlisted recipient but missing token file -> CONFIG_ERROR
    with pytest.raises(IntegrationError) as exc3:
        await GmailAdapter(s_allow).send_notification(
            recipient="approved-test@example.com",
            subject="Subj",
            body="Body",
            idempotency_key="k4",
        )
    assert exc3.value.category == IntegrationErrorCategory.CONFIG_ERROR


@pytest.mark.anyio
async def test_gmail_pre_retry_verification_prevents_duplicate_on_rate_limit(tmp_path: Path) -> None:
    """When attempt 1 hits 429, pre-retry Sent lookup detects delivered message and avoids duplicate."""
    token_file = _write_token(tmp_path, GMAIL_REQUIRED_SCOPES)
    settings = Settings(
        INTEGRATION_MODE="LIVE_DEMO_MODE",
        GOOGLE_OAUTH_TOKEN_FILE=token_file,
        LIVE_RECIPIENT_ALLOWLIST="approved-test@example.com",
        INTEGRATION_MAX_RETRIES=2,
    )

    def handler(request: httpx.Request) -> httpx.Response:
        if request.method == "POST":
            return httpx.Response(429, json={"error": "rate_limited"})
        if request.method == "GET" and "messages" in str(request.url):
            return httpx.Response(200, json={"messages": [{"id": "gmail-live-999"}]})
        return httpx.Response(404)

    class ReusableClient(httpx.AsyncClient):
        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return None

    client = ReusableClient(transport=httpx.MockTransport(handler))
    try:
        adapter = GmailAdapter(settings=settings, http_client=client)
        res = await adapter.send_notification(
            recipient="approved-test@example.com",
            subject="Acme Drive",
            body="Details",
            idempotency_key="k-rate-limit",
        )
        assert res.message_id == "gmail-live-999"
        assert res.duplicate_prevented is True
        assert res.simulated is False
    finally:
        await client.aclose()


@pytest.mark.anyio
async def test_sheets_and_calendar_prevent_duplicates_in_live_mode(tmp_path: Path) -> None:
    """Sheets updates existing drive row and Calendar returns existing event without duplicating."""
    token_file = _write_token(
        tmp_path, SHEETS_REQUIRED_SCOPES + CALENDAR_REQUIRED_SCOPES
    )
    settings = Settings(
        INTEGRATION_MODE="LIVE_DEMO_MODE",
        GOOGLE_OAUTH_TOKEN_FILE=token_file,
        GOOGLE_SHEETS_SPREADSHEET_ID="sheet-123",
    )

    def handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if "sheets.googleapis.com" in url and request.method == "GET":
            return httpx.Response(200, json={"values": [["drive_code"], ["DRV-100"]]})
        if "sheets.googleapis.com" in url and request.method == "PUT":
            return httpx.Response(200, json={"updatedRange": "Sheet1!A2:F2"})
        if "calendar/v3" in url and request.method == "GET":
            return httpx.Response(200, json={"items": [{"id": "cal-existing-55"}]})
        return httpx.Response(500)

    class ReusableClient(httpx.AsyncClient):
        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return None

    client = ReusableClient(transport=httpx.MockTransport(handler))
    try:
        s_res = await SheetsAdapter(settings=settings, http_client=client).upsert_drive_summary(
            drive_code="DRV-100",
            row_values=["DRV-100", "Acme", "SDE", "7.5", 10, "active"],
        )
        assert s_res.duplicate_prevented is True
        assert s_res.sheet_row_id == "Sheet1!A2:F2"

        c_res = await CalendarAdapter(settings=settings, http_client=client).create_or_update_event(
            event_key="DRV-100",
            summary="Acme Drive",
            start_iso="2026-12-20T10:00:00Z",
            end_iso="2026-12-20T12:00:00Z",
            description="SDE",
        )
        assert c_res.duplicate_prevented is True
        assert c_res.calendar_event_id == "cal-existing-55"
    finally:
        await client.aclose()


def test_integrations_status_endpoint_sanitized() -> None:
    """Status endpoint reports adapter readiness without exposing tokens or allowlist emails."""
    with TestClient(app) as client:
        res = client.get("/api/v1/integrations/status")
        assert res.status_code == 200
        data = res.json()
        assert data["integration_mode"] in {"TEST_MODE", "LIVE_DEMO_MODE"}
        assert len(data["adapters"]) == 3
        serialized = json.dumps(data)
        assert "access_token" not in serialized
        assert "refresh_token" not in serialized
