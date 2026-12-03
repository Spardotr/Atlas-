"""SQL for the email outbox. Only the notifications module reads or writes outbox_email."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime
from typing import Any
from uuid import UUID

from psycopg import Connection
from psycopg.types.json import Jsonb


def insert(
    conn: Connection, *, recipient: str, template: str, payload: Mapping[str, Any], purpose: str, at: datetime
) -> UUID:
    row = conn.execute(
        """
        INSERT INTO outbox_email (recipient, template, payload, purpose, created_at, next_attempt_at)
        VALUES (%(recipient)s, %(template)s, %(payload)s, %(purpose)s, %(at)s, %(at)s)
        RETURNING id
        """,
        {"recipient": recipient, "template": template, "payload": Jsonb(dict(payload)), "purpose": purpose, "at": at},
    ).fetchone()
    return row["id"]


def claim_next(conn: Connection, *, now: datetime) -> dict[str, Any] | None:
    """Lock the oldest email that is due. Other workers skip it until this transaction ends."""
    return conn.execute(
        """
        SELECT id, recipient, template, purpose, payload, attempts
        FROM outbox_email
        WHERE status = 'pending' AND next_attempt_at <= %s
        ORDER BY next_attempt_at, created_at
        LIMIT 1
        FOR UPDATE SKIP LOCKED
        """,
        (now,),
    ).fetchone()


def mark_sent(conn: Connection, email_id: UUID, *, at: datetime, provider_message_id: str | None) -> None:
    conn.execute(
        """
        UPDATE outbox_email
        SET status = 'sent', sent_at = %s, provider_message_id = %s, attempts = attempts + 1, last_error = NULL
        WHERE id = %s
        """,
        (at, provider_message_id, email_id),
    )


def schedule_retry(conn: Connection, email_id: UUID, *, error: str, at: datetime) -> None:
    conn.execute(
        "UPDATE outbox_email SET attempts = attempts + 1, last_error = %s, next_attempt_at = %s WHERE id = %s",
        (error, at, email_id),
    )


def postpone(conn: Connection, email_id: UUID, *, error: str, at: datetime) -> None:
    """Later, without counting the attempt: the quota was used up, the email is fine."""
    conn.execute(
        "UPDATE outbox_email SET last_error = %s, next_attempt_at = %s WHERE id = %s", (error, at, email_id)
    )


def mark_failed(conn: Connection, email_id: UUID, *, error: str) -> None:
    conn.execute(
        "UPDATE outbox_email SET status = 'failed', attempts = attempts + 1, last_error = %s WHERE id = %s",
        (error, email_id),
    )


def mark_unsent(conn: Connection, email_id: UUID, *, status: str, reason: str) -> None:
    """Closed without trying to deliver it: 'skipped' or 'cancelled'."""
    conn.execute("UPDATE outbox_email SET status = %s, last_error = %s WHERE id = %s", (status, reason, email_id))


def forget_recipient(conn: Connection, recipient: str) -> int:
    """HU-35: pending emails are cancelled, and the address is erased from every row."""
    return conn.execute(
        """
        UPDATE outbox_email
        SET status = CASE WHEN status = 'pending' THEN 'cancelled' ELSE status END, recipient = NULL
        WHERE recipient = %s
        """,
        (recipient,),
    ).rowcount


def cancel_pending(conn: Connection, *, template: str, match: Mapping[str, Any]) -> int:
    """Cancel the pending emails of a template whose payload contains `match`."""
    return conn.execute(
        """
        UPDATE outbox_email SET status = 'cancelled'
        WHERE status = 'pending' AND template = %s AND payload @> %s
        """,
        (template, Jsonb(dict(match))),
    ).rowcount
