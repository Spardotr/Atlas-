"""Test data written straight to the database, and a helper to act as a signed-in user.

Production code never inserts this way; tests use it to set up the state each story starts from.
"""

from __future__ import annotations

import itertools
from datetime import date, datetime
from typing import Any
from uuid import UUID, uuid4

from flask.testing import FlaskClient
from psycopg import Connection, sql

from app.shared.auth import SESSION_USER_KEY

_application_numbers = itertools.count(1)

DECLARED_AT = datetime.fromisoformat("2026-11-01T09:00:00-05:00")

VALID_FORM = {
    "full_name": "Valentina Rojas",
    "program": "Ingeniería de Sistemas y Computación",
    "semester": 5,
    "availability": "Entre 5 y 10 h por semana",
    "motivation": "Me interesa la robótica móvil.",
}


def insert_row(conn: Connection, table: str, values: dict[str, Any]) -> UUID:
    query = sql.SQL("INSERT INTO {} ({}) VALUES ({}) RETURNING id").format(
        sql.Identifier(table),
        sql.SQL(", ").join(map(sql.Identifier, values)),
        sql.SQL(", ").join(sql.Placeholder() * len(values)),
    )
    return conn.execute(query, list(values.values())).fetchone()["id"]


def insert_user(conn: Connection, **values: Any) -> UUID:
    values.setdefault("email", f"usuario.{uuid4().hex[:8]}@unal.edu.co")
    values.setdefault("role", "student")
    return insert_row(conn, "app_user", values)


def insert_seedbed(conn: Connection, **values: Any) -> UUID:
    values.setdefault("name", f"Semillero {uuid4().hex[:6]}")
    values.setdefault("area", "Robótica y control")
    values.setdefault("research_group", "Grupo de prueba")
    values.setdefault("director_email", f"director.{uuid4().hex[:8]}@unal.edu.co")
    return insert_row(conn, "seedbed", values)


def insert_line(conn: Connection, seedbed_id: UUID, name: str) -> UUID:
    return insert_row(conn, "research_line", {"seedbed_id": seedbed_id, "name": name})


def insert_call(conn: Connection, seedbed_id: UUID, **values: Any) -> UUID:
    values.setdefault("term", "2026-2")
    values.setdefault("closes_on", date(2026, 12, 15))
    values.setdefault("seats", 3)
    return insert_row(conn, "open_call", {"seedbed_id": seedbed_id, **values})


def insert_consent(conn: Connection, user_id: UUID, **values: Any) -> UUID:
    values.setdefault("purpose", "application")
    values.setdefault("notice_version", "v1.0")
    values.setdefault("granted_at", DECLARED_AT)  # before the tests' fixed clock
    return insert_row(conn, "consent", {"user_id": user_id, **values})


def insert_application(conn: Connection, **values: Any) -> UUID:
    """Creates the seedbed, call, student and consent it needs unless they are given."""
    if "call_id" not in values:
        values["call_id"] = insert_call(conn, insert_seedbed(conn))
    if "student_id" not in values:
        values["student_id"] = insert_user(conn)
    if "consent_id" not in values:
        values["consent_id"] = insert_consent(conn, values["student_id"])
    # Year 2000: never collides with the numbers the service takes from the real counter.
    values.setdefault("number", f"ATL-2000-{next(_application_numbers):04d}")
    values.setdefault("availability", "Entre 5 y 10 h por semana")
    changed_at = values.get("decided_at") or values.get("submitted_at")
    if changed_at is not None:
        values.setdefault("status_changed_at", changed_at)
    return insert_row(conn, "application", values)


# People with a role --------------------------------------------------------------------------


def make_student(conn: Connection, *, declared: bool = True, consent: bool = False, **values: Any) -> dict[str, Any]:
    values.setdefault("email", f"estudiante.{uuid4().hex[:8]}@unal.edu.co")
    if declared:
        values.setdefault("adult_declared_at", DECLARED_AT)
    user_id = insert_user(conn, role="student", **values)
    consent_id = insert_consent(conn, user_id, granted_at=DECLARED_AT) if consent else None
    return {"id": user_id, "email": values["email"], "consent_id": consent_id}


def make_director(conn: Connection, **seedbed_values: Any) -> dict[str, Any]:
    """A director user and the seedbed they direct."""
    email = f"director.{uuid4().hex[:8]}@unal.edu.co"
    user_id = insert_user(conn, email=email, role="director", full_name="Prof. Directora")
    seedbed_id = insert_seedbed(conn, director_email=email, director_id=user_id, **seedbed_values)
    return {"id": user_id, "email": email, "seedbed_id": seedbed_id}


def make_vice_dean(conn: Connection) -> dict[str, Any]:
    email = "vicedecanatura@unal.edu.co"
    return {"id": insert_user(conn, email=email, role="vice_dean"), "email": email}


def sign_in(client: FlaskClient, user_id: UUID) -> FlaskClient:
    with client.session_transaction() as session:
        session[SESSION_USER_KEY] = str(user_id)
    return client
