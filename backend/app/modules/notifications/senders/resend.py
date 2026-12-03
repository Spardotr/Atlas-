"""Resend over HTTPS: POST https://api.resend.com/emails.

A plain HTTP client instead of the SDK, to control the Idempotency-Key header, the retries and the
error codes. Error messages are never kept: some of them quote email addresses.
"""

from __future__ import annotations

import re
from typing import Any

import httpx

from app.modules.notifications.senders import (
    DailyQuotaExceeded,
    PermanentDeliveryError,
    SendingSuspended,
    TemporaryDeliveryError,
)
from app.modules.notifications.templates import EmailMessage

API_URL = "https://api.resend.com/emails"
TIMEOUT_SECONDS = 10.0
ERROR_NAME = re.compile(r"^[a-z0-9_]{1,60}$")


class ResendSender:
    def __init__(self, *, api_key: str, from_address: str, client: httpx.Client | None = None) -> None:
        self._api_key = api_key
        self._from = from_address
        self._client = client or httpx.Client(timeout=TIMEOUT_SECONDS, headers={"User-Agent": "atlas-worker"})

    def send(self, recipient: str, message: EmailMessage, *, idempotency_key: str) -> str | None:
        body: dict[str, Any] = {
            "from": self._from,
            "to": [recipient],
            "subject": message.subject,
            "text": message.text_body,
        }
        if message.html_body is not None:
            body["html"] = message.html_body
        try:
            response = self._client.post(
                API_URL,
                json=body,
                # The same key within 24 hours never delivers twice, even if the worker crashed
                # after sending and before saving.
                headers={"Authorization": f"Bearer {self._api_key}", "Idempotency-Key": idempotency_key},
            )
        except httpx.HTTPError as error:
            raise TemporaryDeliveryError(type(error).__name__) from None
        if response.is_success:
            return _message_id(response)
        raise _delivery_error(response)


def _json(response: httpx.Response) -> dict[str, Any]:
    try:
        body = response.json()
    except ValueError:
        return {}
    return body if isinstance(body, dict) else {}


def _message_id(response: httpx.Response) -> str | None:
    """Accepted is accepted: a missing id must not cause a second delivery."""
    value = _json(response).get("id")
    return value if isinstance(value, str) else None


def _retry_after(response: httpx.Response) -> float | None:
    try:
        seconds = float(response.headers.get("retry-after", ""))
    except ValueError:
        return None
    return seconds if 0 <= seconds < 86_400 else None


def _delivery_error(response: httpx.Response) -> Exception:
    status = response.status_code
    raw = _json(response).get("name")
    name = raw if isinstance(raw, str) and ERROR_NAME.match(raw) else "unknown"
    code = f"{status} {name}"
    if name == "daily_quota_exceeded":
        return DailyQuotaExceeded(code)
    if name in ("monthly_quota_exceeded", "email_above_quota"):
        return SendingSuspended(code)
    if status in (408, 429) or status >= 500:
        return TemporaryDeliveryError(code, retry_after=_retry_after(response))
    if name == "concurrent_idempotent_requests":  # another attempt with this key is in progress
        return TemporaryDeliveryError(code)
    return PermanentDeliveryError(code)
