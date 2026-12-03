"""SQL for open_call and call_alert. Only the calls module reads or writes these tables.

A call closes by itself at 23:59 (America/Bogota) of closes_on. Every query computes the effective
status from the `now` it receives, so no scheduled job is needed (HU-32).
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from datetime import date, datetime
from typing import Any
from uuid import UUID

from psycopg import Connection, sql

_CLOSES_AT = "((c.closes_on + time '23:59') AT TIME ZONE 'America/Bogota')"
COLUMNS = f"""
    c.id, c.seedbed_id, c.term, c.status, c.closes_on, c.seats, c.opened_at, c.closed_at,
    {_CLOSES_AT} AS closes_at,
    (c.status = 'open' AND %(now)s < {_CLOSES_AT}) AS is_open
"""


def latest_for_seedbeds(conn: Connection, seedbed_ids: Iterable[UUID], *, now: datetime) -> list[dict[str, Any]]:
    return conn.execute(
        f"""
        SELECT DISTINCT ON (c.seedbed_id) {COLUMNS}
        FROM open_call c
        WHERE c.seedbed_id = ANY(%(ids)s)
        ORDER BY c.seedbed_id, c.opened_at DESC, c.id
        """,
        {"ids": list(seedbed_ids), "now": now},
    ).fetchall()


def for_seedbed(conn: Connection, seedbed_id: UUID, *, now: datetime) -> list[dict[str, Any]]:
    return conn.execute(
        f"SELECT {COLUMNS} FROM open_call c WHERE c.seedbed_id = %(id)s ORDER BY c.opened_at DESC",
        {"id": seedbed_id, "now": now},
    ).fetchall()


def get(conn: Connection, call_id: UUID, *, now: datetime, lock: str = "") -> dict[str, Any] | None:
    """lock: '' (none), 'FOR SHARE' or 'FOR UPDATE'."""
    assert lock in ("", "FOR SHARE", "FOR UPDATE")
    return conn.execute(
        f"SELECT {COLUMNS} FROM open_call c WHERE c.id = %(id)s {lock}", {"id": call_id, "now": now}
    ).fetchone()


def get_many(conn: Connection, call_ids: Iterable[UUID], *, now: datetime) -> list[dict[str, Any]]:
    return conn.execute(
        f"SELECT {COLUMNS} FROM open_call c WHERE c.id = ANY(%(ids)s)", {"ids": list(call_ids), "now": now}
    ).fetchall()


def find_open_row(conn: Connection, seedbed_id: UUID, *, now: datetime) -> dict[str, Any] | None:
    """The row still marked 'open' for the seedbed, even if its date already passed. Locked."""
    return conn.execute(
        f"SELECT {COLUMNS} FROM open_call c WHERE c.seedbed_id = %(id)s AND c.status = 'open' FOR UPDATE",
        {"id": seedbed_id, "now": now},
    ).fetchone()


def insert(conn: Connection, *, seedbed_id: UUID, term: str, closes_on: date, seats: int, opened_at: datetime) -> UUID:
    return conn.execute(
        """
        INSERT INTO open_call (seedbed_id, term, closes_on, seats, opened_at)
        VALUES (%s, %s, %s, %s, %s)
        RETURNING id
        """,
        (seedbed_id, term, closes_on, seats, opened_at),
    ).fetchone()["id"]


def close(conn: Connection, call_id: UUID, *, closed_at: datetime) -> None:
    conn.execute(
        "UPDATE open_call SET status = 'closed', closed_at = %s WHERE id = %s AND status = 'open'",
        (closed_at, call_id),
    )


def update(conn: Connection, call_id: UUID, values: Mapping[str, Any]) -> None:
    if not values:
        return
    assignments = sql.SQL(", ").join(
        sql.SQL("{} = {}").format(sql.Identifier(column), sql.Placeholder(column)) for column in values
    )
    conn.execute(
        sql.SQL("UPDATE open_call SET {} WHERE id = {}").format(assignments, sql.Placeholder("id")),
        {**values, "id": call_id},
    )


# call_alert (HU-13, HU-14) --------------------------------------------------------------------

_ACTIVE_ALERT = "notified_at IS NULL AND cancelled_at IS NULL"


def lock_alerts(conn: Connection, seedbed_id: UUID) -> None:
    """Serializes asking for an alert and opening a call of the same seedbed until the transaction
    ends: an alert either sees the open call or is there when the emails are queued."""
    conn.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))", (f"call_alert:{seedbed_id}",))


def active_alerts(conn: Connection, user_id: UUID) -> list[dict[str, Any]]:
    return conn.execute(
        f"SELECT id, seedbed_id, created_at FROM call_alert WHERE user_id = %s AND {_ACTIVE_ALERT} ORDER BY created_at, id",
        (user_id,),
    ).fetchall()


def find_alert(conn: Connection, user_id: UUID, seedbed_id: UUID) -> dict[str, Any] | None:
    return conn.execute(
        f"SELECT id, seedbed_id, created_at FROM call_alert WHERE user_id = %s AND seedbed_id = %s AND {_ACTIVE_ALERT}",
        (user_id, seedbed_id),
    ).fetchone()


def insert_alert(conn: Connection, *, user_id: UUID, seedbed_id: UUID, consent_id: UUID, at: datetime) -> dict[str, Any]:
    return conn.execute(
        """
        INSERT INTO call_alert (user_id, seedbed_id, consent_id, created_at)
        VALUES (%s, %s, %s, %s)
        RETURNING id, seedbed_id, created_at
        """,
        (user_id, seedbed_id, consent_id, at),
    ).fetchone()


def cancel_alerts(conn: Connection, user_id: UUID, *, at: datetime, seedbed_id: UUID | None = None) -> int:
    """One active alert, or all of the user's when no seedbed is given."""
    return conn.execute(
        f"""
        UPDATE call_alert SET cancelled_at = %(at)s
        WHERE user_id = %(user)s AND {_ACTIVE_ALERT} AND (%(seedbed)s::uuid IS NULL OR seedbed_id = %(seedbed)s)
        """,
        {"at": at, "user": user_id, "seedbed": seedbed_id},
    ).rowcount


def spend_alerts(conn: Connection, seedbed_id: UUID, *, at: datetime) -> list[UUID]:
    """Mark the seedbed's active alerts as notified and return whom to write to."""
    rows = conn.execute(
        f"UPDATE call_alert SET notified_at = %s WHERE seedbed_id = %s AND {_ACTIVE_ALERT} RETURNING user_id",
        (at, seedbed_id),
    ).fetchall()
    return [row["user_id"] for row in rows]


def delete_alerts(conn: Connection, user_id: UUID) -> int:
    return conn.execute("DELETE FROM call_alert WHERE user_id = %s", (user_id,)).rowcount
