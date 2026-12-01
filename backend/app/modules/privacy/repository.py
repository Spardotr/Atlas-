"""SQL for consent. Only the privacy module reads or writes this table. Rows are never deleted."""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from psycopg import Connection

COLUMNS = "id, user_id, purpose, notice_version, granted_at, revoked_at"


def valid(conn: Connection, user_id: UUID, purpose: str, *, lock: bool = False) -> dict[str, Any] | None:
    suffix = " FOR UPDATE" if lock else ""
    return conn.execute(
        f"SELECT {COLUMNS} FROM consent WHERE user_id = %s AND purpose = %s AND revoked_at IS NULL{suffix}",
        (user_id, purpose),
    ).fetchone()


def get(conn: Connection, consent_id: UUID, *, lock: bool = False) -> dict[str, Any] | None:
    suffix = " FOR UPDATE" if lock else ""
    return conn.execute(f"SELECT {COLUMNS} FROM consent WHERE id = %s{suffix}", (consent_id,)).fetchone()


def history(conn: Connection, user_id: UUID) -> list[dict[str, Any]]:
    return conn.execute(
        f"SELECT {COLUMNS} FROM consent WHERE user_id = %s ORDER BY granted_at DESC, id", (user_id,)
    ).fetchall()


def insert(conn: Connection, *, user_id: UUID, purpose: str, notice_version: str, granted_at: datetime) -> dict[str, Any]:
    return conn.execute(
        f"""
        INSERT INTO consent (user_id, purpose, notice_version, granted_at)
        VALUES (%s, %s, %s, %s)
        RETURNING {COLUMNS}
        """,
        (user_id, purpose, notice_version, granted_at),
    ).fetchone()


def revoke(conn: Connection, consent_id: UUID, *, at: datetime) -> None:
    conn.execute("UPDATE consent SET revoked_at = %s WHERE id = %s AND revoked_at IS NULL", (at, consent_id))


def revoke_all(conn: Connection, user_id: UUID, *, at: datetime) -> int:
    return conn.execute(
        "UPDATE consent SET revoked_at = %s WHERE user_id = %s AND revoked_at IS NULL", (at, user_id)
    ).rowcount
