"""SQL for application. Only the applications module reads or writes this table."""

from __future__ import annotations

from collections.abc import Iterable
from datetime import datetime
from typing import Any
from uuid import UUID

from psycopg import Connection

COLUMNS = """
    a.id, a.number, a.call_id, a.student_id, a.consent_id, a.availability, a.motivation, a.status,
    a.submitted_at, a.decided_at, a.decided_by, a.status_changed_at
"""
OPEN_STATUSES = ("submitted", "in_review")
ACTIVE_STATUSES = ("submitted", "in_review", "accepted")


def next_number(conn: Connection, year: int) -> str:
    return conn.execute("SELECT next_application_number(%s::integer) AS number", (year,)).fetchone()["number"]


def insert(
    conn: Connection,
    *,
    number: str,
    call_id: UUID,
    student_id: UUID,
    consent_id: UUID,
    availability: str,
    motivation: str | None,
    submitted_at: datetime,
) -> dict[str, Any]:
    return conn.execute(
        f"""
        INSERT INTO application AS a
            (number, call_id, student_id, consent_id, availability, motivation, submitted_at, status_changed_at)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        RETURNING {COLUMNS}
        """,
        (number, call_id, student_id, consent_id, availability, motivation, submitted_at, submitted_at),
    ).fetchone()


def has_active(conn: Connection, call_id: UUID, student_id: UUID) -> bool:
    return (
        conn.execute(
            "SELECT 1 FROM application WHERE call_id = %s AND student_id = %s AND status = ANY(%s)",
            (call_id, student_id, list(ACTIVE_STATUSES)),
        ).fetchone()
        is not None
    )


def get(conn: Connection, application_id: UUID, *, lock: bool = False) -> dict[str, Any] | None:
    suffix = " FOR UPDATE" if lock else ""
    return conn.execute(f"SELECT {COLUMNS} FROM application a WHERE a.id = %s{suffix}", (application_id,)).fetchone()


def for_student(conn: Connection, student_id: UUID) -> list[dict[str, Any]]:
    return conn.execute(
        f"SELECT {COLUMNS} FROM application a WHERE a.student_id = %s ORDER BY a.submitted_at DESC", (student_id,)
    ).fetchall()


def for_calls(conn: Connection, call_ids: Iterable[UUID]) -> list[dict[str, Any]]:
    """In order of arrival. Atlas never ranks applications (HU-19)."""
    return conn.execute(
        f"SELECT {COLUMNS} FROM application a WHERE a.call_id = ANY(%s) ORDER BY a.submitted_at, a.number",
        (list(call_ids),),
    ).fetchall()


def accepted_counts(conn: Connection, call_ids: Iterable[UUID]) -> dict[UUID, int]:
    rows = conn.execute(
        "SELECT call_id, count(*) AS n FROM application WHERE call_id = ANY(%s) AND status = 'accepted' GROUP BY call_id",
        (list(call_ids),),
    ).fetchall()
    return {row["call_id"]: row["n"] for row in rows}


# Every status change sets status_changed_at in the same statement (HU-23).


def start_review(conn: Connection, application_id: UUID, *, at: datetime) -> bool:
    """'submitted' becomes 'in_review'; any other status stays as it is."""
    return (
        conn.execute(
            """
            UPDATE application SET status = 'in_review', status_changed_at = %s
            WHERE id = %s AND status = 'submitted'
            """,
            (at, application_id),
        ).rowcount
        == 1
    )


def decide(conn: Connection, application_id: UUID, *, status: str, decided_by: UUID, at: datetime) -> None:
    conn.execute(
        """
        UPDATE application SET status = %s, decided_by = %s, decided_at = %s, status_changed_at = %s
        WHERE id = %s
        """,
        (status, decided_by, at, at, application_id),
    )


def withdraw_open_for_student(conn: Connection, student_id: UUID, *, at: datetime) -> list[UUID]:
    rows = conn.execute(
        """
        UPDATE application SET status = 'withdrawn', status_changed_at = %s
        WHERE student_id = %s AND status = ANY(%s)
        RETURNING id
        """,
        (at, student_id, list(OPEN_STATUSES)),
    ).fetchall()
    return [row["id"] for row in rows]


def claim_reminder(conn: Connection, *, submitted_before: datetime, at: datetime) -> dict[str, Any] | None:
    """The oldest open application without a reminder, marked as reminded. Another worker skips it."""
    return conn.execute(
        f"""
        UPDATE application AS a SET reminder_sent_at = %(at)s
        WHERE a.id = (
            SELECT id FROM application
            WHERE status = ANY(%(open)s) AND reminder_sent_at IS NULL AND submitted_at < %(before)s
            ORDER BY submitted_at, id
            LIMIT 1
            FOR UPDATE SKIP LOCKED
        )
        RETURNING {COLUMNS}
        """,
        {"at": at, "open": list(OPEN_STATUSES), "before": submitted_before},
    ).fetchone()


def erase_answers_of_student(conn: Connection, student_id: UUID) -> None:
    conn.execute(
        "UPDATE application SET availability = NULL, motivation = NULL WHERE student_id = %s",
        (student_id,),
    )
