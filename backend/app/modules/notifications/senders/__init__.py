"""Email delivery behind the EmailSender interface. EMAIL_BACKEND picks the implementation.

resend   Pruebas and UAT: HTTPS API (Railway blocks outgoing SMTP)
smtp     local development: Mailpit
console  automated tests: nothing leaves the process

A sender raises one of the errors below; any other exception counts as a temporary failure.
"""

from __future__ import annotations

from typing import Protocol

from app.modules.notifications.templates import EmailMessage


class EmailSender(Protocol):
    def send(self, recipient: str, message: EmailMessage, *, idempotency_key: str) -> str | None:
        """Deliver one email and return the provider's message id, if it gives one."""


class DeliveryError(Exception):
    """`code` is safe to store and log: it never carries addresses or content."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


class TemporaryDeliveryError(DeliveryError):
    """Worth retrying later, not before `retry_after` seconds when the provider asks for it."""

    def __init__(self, code: str, *, retry_after: float | None = None) -> None:
        super().__init__(code)
        self.retry_after = retry_after


class PermanentDeliveryError(DeliveryError):
    """The request itself is wrong (data, key or domain): retrying would fail the same way."""


class DailyQuotaExceeded(DeliveryError):
    """Nothing else can be sent until midnight UTC."""


class SendingSuspended(DeliveryError):
    """The monthly quota is used up: sending stops until the team extends it."""
