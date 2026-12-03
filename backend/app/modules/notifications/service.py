"""Notifications service: other modules enqueue emails here; the worker dispatches them.

No module calls the email provider directly: they write to the outbox in their own transaction.
"""

from __future__ import annotations

import logging
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import UUID

from app.modules.notifications import repository
from app.modules.notifications.senders import (
    DailyQuotaExceeded,
    EmailSender,
    PermanentDeliveryError,
    SendingSuspended,
    TemporaryDeliveryError,
)
from app.modules.notifications.templates import Template
from app.shared.clock import Clock
from app.shared.db import Database

logger = logging.getLogger(__name__)

APPLICATION = "application"
NOTICES = "notices"
PURPOSES = (APPLICATION, NOTICES)

MAX_ATTEMPTS = 8
FIRST_RETRY = timedelta(seconds=30)
MAX_RETRY_DELAY = timedelta(hours=6)
MAX_PROVIDER_PAUSE = timedelta(minutes=15)
SUSPENDED_PAUSE = timedelta(hours=1)


class NotificationService:
    def __init__(self, db: Database, clock: Clock, templates: Mapping[str, Template]) -> None:
        self._db = db
        self._clock = clock
        self._templates = templates

    def enqueue(
        self, *, recipient: str, template: str, payload: Mapping[str, Any], purpose: str = APPLICATION
    ) -> UUID:
        """Write an email to the outbox. Called inside the caller's transaction, it commits or
        rolls back together with the caller's changes."""
        if template not in self._templates:
            raise ValueError(f"Unknown email template: {template}")
        if purpose not in PURPOSES:
            raise ValueError(f"Unknown email purpose: {purpose}")
        with self._db.transaction() as conn:
            return repository.insert(
                conn, recipient=recipient, template=template, payload=payload, purpose=purpose, at=self._clock.now()
            )

    def forget_recipient(self, recipient: str) -> int:
        """HU-35: cancel what is pending for a deleted profile and erase its address from the outbox."""
        with self._db.transaction() as conn:
            return repository.forget_recipient(conn, recipient)

    def cancel_pending(self, *, template: str, match: Mapping[str, Any]) -> int:
        with self._db.transaction() as conn:
            return repository.cancel_pending(conn, template=template, match=match)


@dataclass(frozen=True)
class RecipientPolicy:
    """Who may receive email in this environment. The default lets nobody receive anything.

    `is_confirmed` adds the people who signed in with Google, and leaves out every address that
    nobody proved to own.
    """

    allow_all: bool = False
    allowed: frozenset[str] = frozenset()
    is_confirmed: Callable[[str], bool] | None = None

    def allows(self, recipient: str) -> bool:
        address = recipient.lower()
        if self.allow_all or address in self.allowed:
            return True
        return self.is_confirmed is not None and self.is_confirmed(address)


class OutboxDispatcher:
    """Sends due outbox emails one by one, each in its own transaction (at-least-once delivery).

    The row id is the idempotency key, so a provider that honors it delivers each email once even if
    the worker stops after sending and before saving. Logs carry the row id, the template, the status
    and the provider's id: never the address or the content.
    """

    def __init__(
        self,
        db: Database,
        clock: Clock,
        sender: EmailSender,
        templates: Mapping[str, Template],
        *,
        recipients: RecipientPolicy,
        notices_allowed: Callable[[str], bool],
        max_attempts: int = MAX_ATTEMPTS,
        min_interval: float = 0.0,
        sleep: Callable[[float], None] = time.sleep,
        monotonic: Callable[[], float] = time.monotonic,
    ) -> None:
        self._db = db
        self._clock = clock
        self._sender = sender
        self._templates = templates
        self._recipients = recipients
        self._notices_allowed = notices_allowed
        self._max_attempts = max_attempts
        self._min_interval = min_interval
        self._sleep = sleep
        self._monotonic = monotonic
        self._last_send: float | None = None
        self._paused_until: datetime | None = None

    def dispatch_pending(self, limit: int = 50) -> int:
        """Process up to ``limit`` due emails and return how many were processed."""
        processed = 0
        while processed < limit and not self._paused() and self._dispatch_one():
            processed += 1
        return processed

    def _paused(self) -> bool:
        return self._paused_until is not None and self._clock.now() < self._paused_until

    def _wait_turn(self) -> None:
        """Keep under the provider's rate. Called between transactions, so no row stays locked."""
        if self._last_send is None or self._min_interval <= 0:
            return
        wait = self._last_send + self._min_interval - self._monotonic()
        if wait > 0:
            self._sleep(wait)

    def _dispatch_one(self) -> bool:
        self._wait_turn()
        with self._db.transaction() as conn:
            now = self._clock.now()
            email = repository.claim_next(conn, now=now)
            if email is None:
                return False
            email_id, template = email["id"], email["template"]
            if not self._recipients.allows(email["recipient"]):
                repository.mark_unsent(conn, email_id, status="skipped", reason="recipient_not_allowed")
                logger.info("Outbox %s (%s): skipped", email_id, template)
                return True
            if email["purpose"] == NOTICES and not self._notices_allowed(email["recipient"]):
                repository.mark_unsent(conn, email_id, status="cancelled", reason="notices_not_authorized")
                logger.info("Outbox %s (%s): cancelled", email_id, template)
                return True
            try:
                provider_id = self._deliver(email)
            except DailyQuotaExceeded as error:
                repository.postpone(conn, email_id, error=error.code, at=after_midnight_utc(now))
                logger.warning("Outbox %s (%s): pending (%s)", email_id, template, error.code)
            except SendingSuspended as error:
                self._paused_until = now + SUSPENDED_PAUSE
                logger.error(
                    "Outbox %s (%s): pending (%s). Sending is paused until the quota is extended",
                    email_id, template, error.code,
                )  # fmt: skip
                return False
            except PermanentDeliveryError as error:
                repository.mark_failed(conn, email_id, error=error.code)
                logger.error("Outbox %s (%s): failed (%s)", email_id, template, error.code)
            except Exception as error:
                self._retry(conn, email, error, now)
            else:
                repository.mark_sent(conn, email_id, at=self._clock.now(), provider_message_id=provider_id)
                logger.info("Outbox %s (%s): sent %s", email_id, template, provider_id or "")
            return True

    def _deliver(self, email: Mapping[str, Any]) -> str | None:
        render = self._templates.get(email["template"])
        if render is None:
            # Possibly enqueued by a newer version while this worker is still the previous one.
            raise TemporaryDeliveryError("unknown_template")
        try:
            message = render(email["payload"])
        except Exception as error:
            raise PermanentDeliveryError(f"template_error {type(error).__name__}") from None
        self._last_send = self._monotonic()
        return self._sender.send(email["recipient"], message, idempotency_key=f"outbox-{email['id']}")

    def _retry(self, conn: Any, email: Mapping[str, Any], error: Exception, now: datetime) -> None:
        code = error.code if isinstance(error, TemporaryDeliveryError) else type(error).__name__
        attempt = email["attempts"] + 1
        if attempt >= self._max_attempts:
            repository.mark_failed(conn, email["id"], error=code)
            logger.error("Outbox %s (%s): failed after %d attempts (%s)", email["id"], email["template"], attempt, code)
            return
        delay = retry_delay(attempt)
        if isinstance(error, TemporaryDeliveryError) and error.retry_after is not None:
            asked = timedelta(seconds=error.retry_after)
            delay = max(delay, asked)
            # The limit is shared by every email: let the next ones wait too.
            self._paused_until = now + min(asked, MAX_PROVIDER_PAUSE)
        repository.schedule_retry(conn, email["id"], error=code, at=now + delay)
        logger.warning("Outbox %s (%s): pending, attempt %d (%s)", email["id"], email["template"], attempt, code)


def retry_delay(attempt: int) -> timedelta:
    """30 s, 90 s, 4.5 min, 13.5 min... capped. The eight attempts fit in about ten hours, well
    inside the 24 hours that the provider remembers an idempotency key."""
    return min(FIRST_RETRY * 3 ** (attempt - 1), MAX_RETRY_DELAY)


def after_midnight_utc(now: datetime) -> datetime:
    tomorrow = now.astimezone(timezone.utc).date() + timedelta(days=1)
    return datetime(tomorrow.year, tomorrow.month, tomorrow.day, 0, 1, tzinfo=timezone.utc)
