"""Notifications service: other modules enqueue emails here; the worker dispatches them."""

from __future__ import annotations

import logging
from collections.abc import Mapping
from datetime import timedelta
from typing import Any
from uuid import UUID

from app.modules.notifications import repository
from app.modules.notifications.senders import EmailSender
from app.modules.notifications.templates import Template
from app.shared.db import Database

logger = logging.getLogger(__name__)

MAX_ATTEMPTS = 5
MAX_RETRY_DELAY = timedelta(hours=1)


class NotificationService:
    def __init__(self, db: Database, templates: Mapping[str, Template]) -> None:
        self._db = db
        self._templates = templates

    def enqueue(self, *, recipient: str, template: str, payload: Mapping[str, Any]) -> UUID:
        """Write an email to the outbox. Called inside the caller's transaction, it commits or
        rolls back together with the caller's changes."""
        if template not in self._templates:
            raise ValueError(f"Unknown email template: {template}")
        with self._db.transaction() as conn:
            return repository.insert(conn, recipient=recipient, template=template, payload=payload)

    def forget_recipient(self, recipient: str) -> int:
        """HU-35: drop every queued or sent email addressed to a deleted profile."""
        with self._db.transaction() as conn:
            return repository.delete_for_recipient(conn, recipient)


class OutboxDispatcher:
    """Sends due outbox emails one by one, each in its own transaction (at-least-once delivery)."""

    def __init__(
        self,
        db: Database,
        sender: EmailSender,
        templates: Mapping[str, Template],
        *,
        max_attempts: int = MAX_ATTEMPTS,
    ) -> None:
        self._db = db
        self._sender = sender
        self._templates = templates
        self._max_attempts = max_attempts

    def dispatch_pending(self, limit: int = 50) -> int:
        """Process up to ``limit`` due emails and return how many were processed."""
        processed = 0
        while processed < limit and self._dispatch_one():
            processed += 1
        return processed

    def _dispatch_one(self) -> bool:
        with self._db.transaction() as conn:
            email = repository.claim_next(conn)
            if email is None:
                return False
            # Log outbox ids and template names only, never the recipient.
            render = self._templates.get(email["template"])
            if render is None:
                logger.error("Outbox %s: unknown template %r", email["id"], email["template"])
                repository.mark_failed(conn, email["id"], error="unknown_template")
                return True
            attempt = email["attempts"] + 1
            try:
                self._sender.send(email["recipient"], render(email["payload"]))
            except Exception as error:
                reason = type(error).__name__
                if attempt >= self._max_attempts:
                    logger.error("Outbox %s: attempt %d failed (%s); giving up", email["id"], attempt, reason)
                    repository.mark_failed(conn, email["id"], error=reason)
                else:
                    logger.warning("Outbox %s: attempt %d failed (%s); will retry", email["id"], attempt, reason)
                    repository.schedule_retry(conn, email["id"], error=reason, delay=retry_delay(attempt))
                return True
            repository.mark_sent(conn, email["id"])
            logger.info("Outbox %s: sent (%s)", email["id"], email["template"])
            return True


def retry_delay(attempt: int) -> timedelta:
    """1, 2, 4, 8... minutes, capped at one hour."""
    return min(timedelta(minutes=2 ** (attempt - 1)), MAX_RETRY_DELAY)
