"""Authorized Gmail integration interface for fetching recruitment emails."""

from abc import ABC, abstractmethod
from dataclasses import dataclass
import os


@dataclass(frozen=True)
class GmailMessage:
    """Normalized recruitment email retrieved from an authorized Gmail account."""

    message_id: str
    subject: str
    sender: str
    body: str


class GmailProvider(ABC):
    """Abstract interface for authorized Gmail recruitment email retrieval."""

    @abstractmethod
    def is_configured(self) -> bool:
        """Return True when authorized Gmail credentials are available."""

    @abstractmethod
    async def fetch_recruitment_email(
        self,
        message_id: str | None = None,
        query: str | None = None,
    ) -> GmailMessage:
        """Fetch a recruitment email by message ID or search query."""


class GoogleGmailProvider(GmailProvider):
    """Production Gmail API provider (requires authorized OAuth/service account token)."""

    def __init__(self, token_path: str | None = None) -> None:
        self._token_path = token_path or os.getenv("GOOGLE_GMAIL_TOKEN_FILE", "")

    def is_configured(self) -> bool:
        return bool(self._token_path and os.path.exists(self._token_path))

    async def fetch_recruitment_email(
        self,
        message_id: str | None = None,
        query: str | None = None,
    ) -> GmailMessage:
        if not self.is_configured():
            raise RuntimeError(
                "Authorized Gmail credentials are not configured (GOOGLE_GMAIL_TOKEN_FILE missing)."
            )
        raise NotImplementedError(
            "Live Gmail OAuth fetch requires authorized Google Workspace token setup."
        )


def get_gmail_provider() -> GmailProvider:
    """FastAPI dependency returning the configured GmailProvider."""
    return GoogleGmailProvider()
