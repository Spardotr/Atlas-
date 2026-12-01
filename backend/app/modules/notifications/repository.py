"""SQL for the email outbox. Only the notifications module reads or writes outbox_email."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import timedelta
from typing import Any
from uuid import UUID

from psycopg import Connection
from psycopg.types.json import Jsonb


def insert(conn: Connection, *, recipient: str, template: str, payload: Mapping[str, Any]) -> UUID:
    row = conn.execute(
        """
        INSERT INTO outbox_email (recipient, template, payload)
        VALUES (%s, %s, %s)
        RETURNING id
        """,
        (recipient, template, Jsonb(dict(payload))),
    ).fetchone()
    return row["id"]


def claim_next(conn: Connection) -> dict[str, Any] | None:
    """Lock the oldest email that is due. Other workers skip it until this transaction ends."""
    return conn.execute(
        """
        SELECT id, recipient, template, payload, attempts
        FROM outbox_email
        WHERE status = 'pending' AND next_attempt_at <= now()
        ORDER BY next_attempt_at, created_at
        LIMIT 1
        FOR UPDATE SKIP LOCKED
        """
    ).fetchone()


def mark_sent(conn: Connection, email_id: UUID) -> None:
    conn.execute(
        """
        UPDATE outbox_email
        SET status = 'sent', sent_at = now(), attempts = attempts + 1, last_error = NULL
        WHERE id = %s
        """,
        (email_id,),
    )


def schedule_retry(conn: Connection, email_id: UUID, *, error: str, delay: timedelta) -> None:
    conn.execute(
        """
        UPDATE outbox_email
        SET attempts = attempts + 1, last_error = %s, next_attempt_at = now() + %s
        WHERE id = %s
        """,
        (error, delay, email_id),
    )


def delete_for_recipient(conn: Connection, recipient: str) -> int:
    return conn.execute("DELETE FROM outbox_email WHERE recipient = %s", (recipient,)).rowcount


def mark_failed(conn: Connection, email_id: UUID, *, error: str) -> None:
    conn.execute(
        """
        UPDATE outbox_email
        SET status = 'failed', attempts = attempts + 1, last_error = %s
        WHERE id = %s
        """,
        (error, email_id),
    )
