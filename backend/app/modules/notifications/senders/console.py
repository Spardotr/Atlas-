"""Keeps the emails in memory instead of delivering them (automated tests)."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass

from app.modules.notifications.templates import EmailMessage


@dataclass(frozen=True)
class SentEmail:
    recipient: str
    message: EmailMessage
    idempotency_key: str


class ConsoleSender:
    def __init__(self) -> None:
        self.sent: deque[SentEmail] = deque(maxlen=200)

    def send(self, recipient: str, message: EmailMessage, *, idempotency_key: str) -> str | None:
        # Nothing is printed: logs never carry addresses or content.
        self.sent.append(SentEmail(recipient, message, idempotency_key))
        return f"console-{idempotency_key}"
