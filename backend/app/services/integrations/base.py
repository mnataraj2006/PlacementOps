"""Shared resilience, error classification, OAuth loading, and mode separation."""

import asyncio
from dataclasses import dataclass
from enum import Enum
import json
import logging
import os
from typing import Any, Awaitable, Callable, TypeVar

import httpx

logger = logging.getLogger(__name__)
T = TypeVar("T")


class IntegrationMode(str, Enum):
    """Explicit separation between controlled test mocks and live Google Workspace."""

    TEST_MODE = "TEST_MODE"
    LIVE_DEMO_MODE = "LIVE_DEMO_MODE"


class IntegrationErrorCategory(str, Enum):
    """Classified error categories for external provider calls."""

    AUTH_ERROR = "AUTH_ERROR"
    RATE_LIMIT = "RATE_LIMIT"
    TRANSIENT = "TRANSIENT"
    VALIDATION_ERROR = "VALIDATION_ERROR"
    CONFIG_ERROR = "CONFIG_ERROR"


class IntegrationError(Exception):
    """Structured exception raised by external integration adapters."""

    def __init__(
        self,
        category: IntegrationErrorCategory,
        message: str,
        *,
        retryable: bool = False,
        status_code: int | None = None,
    ) -> None:
        super().__init__(message)
        self.category = category
        self.retryable = retryable
        self.status_code = status_code


@dataclass(frozen=True)
class OAuthCredentialInfo:
    """Loaded OAuth access token and granted scopes (never logged)."""

    access_token: str
    scopes: list[str]


def load_oauth_credentials(
    token_file: str,
    required_scopes: list[str] | None = None,
) -> OAuthCredentialInfo:
    """Load OAuth credentials from a local file without exposing secrets in logs."""
    if not token_file or not os.path.exists(token_file):
        raise IntegrationError(
            IntegrationErrorCategory.CONFIG_ERROR,
            "Authorized Google OAuth token file is not configured or missing.",
            retryable=False,
        )

    try:
        with open(token_file, "r", encoding="utf-8") as fh:
            data = json.load(fh)
    except Exception as exc:
        raise IntegrationError(
            IntegrationErrorCategory.CONFIG_ERROR,
            "Unable to parse Google OAuth token file.",
            retryable=False,
        ) from exc

    access_token = str(data.get("token") or data.get("access_token") or "").strip()
    if not access_token:
        raise IntegrationError(
            IntegrationErrorCategory.AUTH_ERROR,
            "OAuth token file does not contain an access token.",
            retryable=False,
        )

    scopes = [str(s) for s in (data.get("scopes") or [])]
    if required_scopes and scopes:
        missing = [s for s in required_scopes if s not in scopes]
        if missing:
            raise IntegrationError(
                IntegrationErrorCategory.AUTH_ERROR,
                f"OAuth token missing required minimum scopes: {missing}",
                retryable=False,
            )

    return OAuthCredentialInfo(access_token=access_token, scopes=scopes)


def classify_http_error(status_code: int, detail: str = "") -> IntegrationError:
    """Map HTTP status codes into classified IntegrationError instances."""
    if status_code in (401, 403):
        return IntegrationError(
            IntegrationErrorCategory.AUTH_ERROR,
            f"Google API authorization failed (HTTP {status_code}).",
            retryable=False,
            status_code=status_code,
        )
    if status_code == 429:
        return IntegrationError(
            IntegrationErrorCategory.RATE_LIMIT,
            "Google API rate limit exceeded (HTTP 429).",
            retryable=True,
            status_code=status_code,
        )
    if status_code >= 500:
        return IntegrationError(
            IntegrationErrorCategory.TRANSIENT,
            f"Google API transient server error (HTTP {status_code}).",
            retryable=True,
            status_code=status_code,
        )
    return IntegrationError(
        IntegrationErrorCategory.VALIDATION_ERROR,
        f"Google API rejected request (HTTP {status_code}): {detail[:160]}",
        retryable=False,
        status_code=status_code,
    )


async def execute_with_resilience(
    operation: Callable[[], Awaitable[T]],
    *,
    timeout_seconds: int = 15,
    max_retries: int = 2,
    verify_before_retry: Callable[[], Awaitable[T | None]] | None = None,
) -> T:
    """Execute an async provider call with timeout, rate-limit backoff, and pre-retry verification."""
    attempts = max(1, max_retries + 1)
    last_error: Exception | None = None

    for attempt in range(1, attempts + 1):
        if attempt > 1 and verify_before_retry is not None:
            existing = await verify_before_retry()
            if existing is not None:
                logger.info("Pre-retry provider verification confirmed action already succeeded.")
                return existing

        try:
            return await asyncio.wait_for(operation(), timeout=timeout_seconds)
        except (asyncio.TimeoutError, httpx.TimeoutException) as exc:
            last_error = IntegrationError(
                IntegrationErrorCategory.TRANSIENT,
                "External integration request timed out.",
                retryable=True,
            )
            logger.warning("Integration timeout on attempt %d/%d", attempt, attempts)
        except IntegrationError as exc:
            last_error = exc
            if not exc.retryable:
                raise
            logger.warning(
                "Retryable integration error (%s) on attempt %d/%d",
                exc.category.value,
                attempt,
                attempts,
            )
        except httpx.HTTPError as exc:
            last_error = IntegrationError(
                IntegrationErrorCategory.TRANSIENT,
                f"HTTP transport error: {exc.__class__.__name__}",
                retryable=True,
            )

        if attempt < attempts:
            await asyncio.sleep(min(0.5 * (2 ** (attempt - 1)), 4.0))

    assert last_error is not None
    raise last_error
