"""Gmail API adapter supporting TEST_MODE and LIVE_DEMO_MODE with allowlist & idempotency."""

import base64
from dataclasses import dataclass
from email.message import EmailMessage
import hashlib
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

GMAIL_REQUIRED_SCOPES = [
    "https://www.googleapis.com/auth/gmail.readonly",
    "https://www.googleapis.com/auth/gmail.send",
]


@dataclass(frozen=True)
class GmailSendResult:
    """Verified outcome of a Gmail notification send."""

    message_id: str
    recipient: str
    mode: str
    simulated: bool
    verified: bool
    duplicate_prevented: bool = False


class GmailAdapter:
    """Resilient Gmail API adapter with recipient allowlist and duplicate-send prevention."""

    def __init__(
        self,
        settings: Settings | None = None,
        http_client: httpx.AsyncClient | None = None,
    ) -> None:
        self._settings = settings or get_settings()
        self._http_client = http_client
        self._sent_idempotency_cache: dict[str, str] = {}

    @property
    def mode(self) -> IntegrationMode:
        return (
            IntegrationMode.LIVE_DEMO_MODE
            if self._settings.INTEGRATION_MODE.upper() == IntegrationMode.LIVE_DEMO_MODE.value
            else IntegrationMode.TEST_MODE
        )

    def status_summary(self) -> dict[str, Any]:
        """Return sanitized connection status without exposing tokens or allowlist emails."""
        token_exists = bool(
            self._settings.GOOGLE_OAUTH_TOKEN_FILE
            and __import__("os").path.exists(self._settings.GOOGLE_OAUTH_TOKEN_FILE)
        )
        return {
            "adapter": "gmail",
            "mode": self.mode.value,
            "credentials_present": token_exists,
            "configured": self.mode == IntegrationMode.TEST_MODE or (
                token_exists and len(self._settings.live_recipient_allowlist_set) > 0
            ),
            "required_scopes": GMAIL_REQUIRED_SCOPES,
            "allowlist_count": len(self._settings.live_recipient_allowlist_set),
        }

    async def send_notification(
        self,
        *,
        recipient: str,
        subject: str,
        body: str,
        idempotency_key: str,
    ) -> GmailSendResult:
        """Send an approved recruitment notification with allowlist & duplicate safeguards."""
        clean_recipient = recipient.strip().lower()
        if not clean_recipient or "@" not in clean_recipient:
            raise IntegrationError(
                IntegrationErrorCategory.VALIDATION_ERROR,
                "Invalid recipient email address.",
                retryable=False,
            )

        # Duplicate prevention check
        if idempotency_key in self._sent_idempotency_cache:
            return GmailSendResult(
                message_id=self._sent_idempotency_cache[idempotency_key],
                recipient=clean_recipient,
                mode=self.mode.value.lower(),
                simulated=(self.mode == IntegrationMode.TEST_MODE),
                verified=True,
                duplicate_prevented=True,
            )

        if self.mode == IntegrationMode.TEST_MODE:
            msg_id = f"test-msg-{hashlib.sha256(idempotency_key.encode()).hexdigest()[:12]}"
            self._sent_idempotency_cache[idempotency_key] = msg_id
            return GmailSendResult(
                message_id=msg_id,
                recipient=clean_recipient,
                mode="test_mode",
                simulated=True,
                verified=True,
            )

        # LIVE_DEMO_MODE safety gates
        allowlist = self._settings.live_recipient_allowlist_set
        if not allowlist:
            raise IntegrationError(
                IntegrationErrorCategory.CONFIG_ERROR,
                "LIVE_RECIPIENT_ALLOWLIST must be configured before sending in LIVE_DEMO_MODE.",
                retryable=False,
            )
        if clean_recipient not in allowlist:
            raise IntegrationError(
                IntegrationErrorCategory.VALIDATION_ERROR,
                f"Recipient '{clean_recipient}' is not in LIVE_RECIPIENT_ALLOWLIST.",
                retryable=False,
            )

        creds = load_oauth_credentials(
            self._settings.GOOGLE_OAUTH_TOKEN_FILE,
            required_scopes=GMAIL_REQUIRED_SCOPES,
        )

        mime_msg = EmailMessage()
        mime_msg["To"] = clean_recipient
        mime_msg["Subject"] = subject
        mime_msg["X-PlacementOps-Idempotency-Key"] = idempotency_key
        mime_msg.set_content(body)
        encoded_raw = base64.urlsafe_b64encode(mime_msg.as_bytes()).decode("ascii")

        async def _verify_existing() -> GmailSendResult | None:
            existing_id = await self._lookup_sent_by_subject_or_key(
                creds.access_token, subject, clean_recipient
            )
            if existing_id:
                self._sent_idempotency_cache[idempotency_key] = existing_id
                return GmailSendResult(
                    message_id=existing_id,
                    recipient=clean_recipient,
                    mode="live_demo_mode",
                    simulated=False,
                    verified=True,
                    duplicate_prevented=True,
                )
            return None

        async def _send_op() -> GmailSendResult:
            async with self._get_client() as client:
                resp = await client.post(
                    "https://gmail.googleapis.com/gmail/v1/users/me/messages/send",
                    headers={"Authorization": f"Bearer {creds.access_token}"},
                    json={"raw": encoded_raw},
                )
                if resp.status_code >= 400:
                    raise classify_http_error(resp.status_code, resp.text)
                payload = resp.json()
                msg_id = str(payload.get("id") or "")
                if not msg_id:
                    raise IntegrationError(
                        IntegrationErrorCategory.TRANSIENT,
                        "Gmail API did not return a message identifier.",
                        retryable=True,
                    )
                self._sent_idempotency_cache[idempotency_key] = msg_id
                return GmailSendResult(
                    message_id=msg_id,
                    recipient=clean_recipient,
                    mode="live_demo_mode",
                    simulated=False,
                    verified=True,
                )

        return await execute_with_resilience(
            _send_op,
            timeout_seconds=self._settings.INTEGRATION_TIMEOUT_SECONDS,
            max_retries=self._settings.INTEGRATION_MAX_RETRIES,
            verify_before_retry=_verify_existing,
        )

    async def _lookup_sent_by_subject_or_key(
        self, access_token: str, subject: str, recipient: str
    ) -> str | None:
        """Check Gmail Sent folder before retrying an ambiguous send."""
        query = f'to:{recipient} subject:"{subject}" in:sent'
        async with self._get_client() as client:
            resp = await client.get(
                "https://gmail.googleapis.com/gmail/v1/users/me/messages",
                headers={"Authorization": f"Bearer {access_token}"},
                params={"q": query, "maxResults": 1},
            )
            if resp.status_code == 200:
                msgs = resp.json().get("messages") or []
                if msgs:
                    return str(msgs[0].get("id"))
        return None

    def _get_client(self) -> httpx.AsyncClient:
        if self._http_client is not None:
            return self._http_client
        return httpx.AsyncClient(timeout=self._settings.INTEGRATION_TIMEOUT_SECONDS)
