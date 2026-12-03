"""SQL for app_user. Only the identity module reads or writes this table."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from datetime import datetime
from typing import Any
from uuid import UUID

from psycopg import Connection, sql

COLUMNS = "id, email, full_name, program, semester, role, adult_declared_at, deleted_at, created_at"


def find_active_by_email(conn: Connection, email: str) -> dict[str, Any] | None:
    return conn.execute(
        f"SELECT {COLUMNS} FROM app_user WHERE email = %s AND deleted_at IS NULL FOR UPDATE", (email,)
    ).fetchone()


def id_of_active_email(conn: Connection, email: str) -> UUID | None:
    row = conn.execute("SELECT id FROM app_user WHERE email = %s AND deleted_at IS NULL", (email,)).fetchone()
    return row["id"] if row else None


def is_confirmed(conn: Connection, email: str) -> bool:
    row = conn.execute(
        "SELECT 1 FROM app_user WHERE email = %s AND deleted_at IS NULL AND email_confirmed_at IS NOT NULL", (email,)
    ).fetchone()
    return row is not None


def confirm_email(conn: Connection, user_id: UUID, *, at: datetime) -> None:
    conn.execute(
        "UPDATE app_user SET email_confirmed_at = %s WHERE id = %s AND email_confirmed_at IS NULL", (at, user_id)
    )


def find_active(conn: Connection, user_id: UUID) -> dict[str, Any] | None:
    return conn.execute(
        f"SELECT {COLUMNS} FROM app_user WHERE id = %s AND deleted_at IS NULL", (user_id,)
    ).fetchone()


def find_many(conn: Connection, user_ids: Iterable[UUID]) -> list[dict[str, Any]]:
    return conn.execute(f"SELECT {COLUMNS} FROM app_user WHERE id = ANY(%s)", (list(user_ids),)).fetchall()


def insert(conn: Connection, *, email: str, full_name: str | None, role: str, created_at: datetime) -> dict[str, Any]:
    return conn.execute(
        f"""
        INSERT INTO app_user (email, full_name, role, created_at)
        VALUES (%s, %s, %s, %s)
        RETURNING {COLUMNS}
        """,
        (email, full_name, role, created_at),
    ).fetchone()


def set_role(conn: Connection, user_id: UUID, role: str) -> None:
    conn.execute("UPDATE app_user SET role = %s WHERE id = %s AND role <> %s", (role, user_id, role))


def declare_adult(conn: Connection, user_id: UUID, *, at: datetime) -> datetime:
    """Records the first declaration; later calls keep the original date."""
    return conn.execute(
        """
        UPDATE app_user SET adult_declared_at = coalesce(adult_declared_at, %s)
        WHERE id = %s
        RETURNING adult_declared_at
        """,
        (at, user_id),
    ).fetchone()["adult_declared_at"]


def update_profile(conn: Connection, user_id: UUID, values: Mapping[str, Any]) -> None:
    if not values:
        return
    assignments = sql.SQL(", ").join(
        sql.SQL("{} = {}").format(sql.Identifier(column), sql.Placeholder(column)) for column in values
    )
    conn.execute(
        sql.SQL("UPDATE app_user SET {} WHERE id = {}").format(assignments, sql.Placeholder("id")),
        {**values, "id": user_id},
    )


def anonymize(conn: Connection, user_id: UUID, *, at: datetime) -> None:
    """HU-35: the row stays as the anchor of legal records, without any personal data."""
    conn.execute(
        """
        UPDATE app_user
        SET email = NULL, full_name = NULL, program = NULL, semester = NULL, email_confirmed_at = NULL,
            deleted_at = %s
        WHERE id = %s
        """,
        (at, user_id),
    )
