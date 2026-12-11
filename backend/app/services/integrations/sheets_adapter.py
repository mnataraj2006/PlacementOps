"""Google Sheets API adapter with TEST_MODE, LIVE_DEMO_MODE, and duplicate row prevention."""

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

SHEETS_REQUIRED_SCOPES = ["https://www.googleapis.com/auth/spreadsheets"]


@dataclass(frozen=True)
class SheetsUpsertResult:
    """Verified outcome of a Google Sheets summary upsert."""

    sheet_row_id: str
    mode: str
    simulated: bool
    verified: bool
    duplicate_prevented: bool = False


class SheetsAdapter:
    """Resilient Google Sheets API v4 adapter."""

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
        sheet_id_set = bool(self._settings.GOOGLE_SHEETS_SPREADSHEET_ID.strip())
        return {
            "adapter": "google_sheets",
            "mode": self.mode.value,
            "credentials_present": token_exists,
            "spreadsheet_configured": sheet_id_set,
            "configured": self.mode == IntegrationMode.TEST_MODE or (token_exists and sheet_id_set),
            "required_scopes": SHEETS_REQUIRED_SCOPES,
        }

    async def upsert_drive_summary(
        self,
        *,
        drive_code: str,
        row_values: list[Any],
        existing_row_id: str | None = None,
    ) -> SheetsUpsertResult:
        """Create or update a drive summary row without creating duplicate rows."""
        if self.mode == IntegrationMode.TEST_MODE:
            row_id = existing_row_id or f"test-row-{drive_code}"
            return SheetsUpsertResult(
                sheet_row_id=row_id,
                mode="test_mode",
                simulated=True,
                verified=True,
                duplicate_prevented=bool(existing_row_id),
            )

        spreadsheet_id = self._settings.GOOGLE_SHEETS_SPREADSHEET_ID.strip()
        if not spreadsheet_id:
            raise IntegrationError(
                IntegrationErrorCategory.CONFIG_ERROR,
                "GOOGLE_SHEETS_SPREADSHEET_ID is not configured.",
                retryable=False,
            )

        creds = load_oauth_credentials(
            self._settings.GOOGLE_OAUTH_TOKEN_FILE,
            required_scopes=SHEETS_REQUIRED_SCOPES,
        )

        async def _op() -> SheetsUpsertResult:
            async with self._get_client() as client:
                # Check column A for existing drive_code to prevent duplicate rows
                read_resp = await client.get(
                    f"https://sheets.googleapis.com/v4/spreadsheets/{spreadsheet_id}/values/A:A",
                    headers={"Authorization": f"Bearer {creds.access_token}"},
                )
                if read_resp.status_code >= 400:
                    raise classify_http_error(read_resp.status_code, read_resp.text)

                col_values = read_resp.json().get("values") or []
                match_row_idx: int | None = None
                for idx, cell_row in enumerate(col_values, start=1):
                    if cell_row and str(cell_row[0]).strip() == drive_code:
                        match_row_idx = idx
                        break

                if match_row_idx is not None:
                    target_range = f"A{match_row_idx}"
                    upd_resp = await client.put(
                        f"https://sheets.googleapis.com/v4/spreadsheets/{spreadsheet_id}/values/{target_range}",
                        headers={"Authorization": f"Bearer {creds.access_token}"},
                        params={"valueInputOption": "USER_ENTERED"},
                        json={"values": [row_values]},
                    )
                    if upd_resp.status_code >= 400:
                        raise classify_http_error(upd_resp.status_code, upd_resp.text)
                    updated_range = upd_resp.json().get("updatedRange", target_range)
                    return SheetsUpsertResult(
                        sheet_row_id=str(updated_range),
                        mode="live_demo_mode",
                        simulated=False,
                        verified=True,
                        duplicate_prevented=True,
                    )

                app_resp = await client.post(
                    f"https://sheets.googleapis.com/v4/spreadsheets/{spreadsheet_id}/values/A1:append",
                    headers={"Authorization": f"Bearer {creds.access_token}"},
                    params={"valueInputOption": "USER_ENTERED"},
                    json={"values": [row_values]},
                )
                if app_resp.status_code >= 400:
                    raise classify_http_error(app_resp.status_code, app_resp.text)
                updates = app_resp.json().get("updates") or {}
                updated_range = updates.get("updatedRange", f"row-{drive_code}")
                return SheetsUpsertResult(
                    sheet_row_id=str(updated_range),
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
