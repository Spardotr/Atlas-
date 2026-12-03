"""Load the fictitious data of the Hito 2 prototype into an empty database.

    docker compose run --rm backend python -m seeds.demo

Dates are relative to the day it runs, like in the prototype: calls close in N days, records were
updated N days ago. It refuses to run if the database already has seedbeds (to start over locally:
docker compose down -v). With --if-empty, that case is not an error: docker compose runs it that way
on every start, so a new local database comes up with the demo data. Demo accounts, through
POST /api/v1/auth/dev-login:
    estudiante.demo@unal.edu.co      student
    director.demo@unal.edu.co        director of "Robótica y Control Móvil"
    director2.demo@unal.edu.co       director of "Aprendizaje Automático Aplicado"
    vicedecanatura.demo@unal.edu.co  vice dean (listed in VICE_DEAN_EMAILS)
"""

from __future__ import annotations

import json
import os
import sys
import unicodedata
from datetime import date, datetime, time, timedelta
from pathlib import Path
from typing import Any

import psycopg
from psycopg.rows import dict_row

from app.shared.clock import BOGOTA, previous_term, term_of

DATA = json.loads((Path(__file__).parent / "prototype_data.json").read_text(encoding="utf-8"))
MESSAGE = "Me interesa aprender y aportar a los proyectos del semillero. (Mensaje de ejemplo)"
AVAILABILITY = ["Menos de 5 h por semana", "Entre 5 y 10 h por semana", "Más de 10 h por semana"]
RESEARCH_GROUP = "Grupo de investigación de la Facultad de Ingeniería (demo)"

# Applications of the current term, as in the prototype: (seedbed index, status, days ago).
# The one marked unauthorized got its consent after submitting, so the HU-26 indicator shows red.
CURRENT_APPLICATIONS = [
    (0, "submitted", 2), (0, "submitted", 4), (0, "submitted", 6),
    (2, "accepted", 14), (2, "accepted", 20), (2, "accepted", 22),
    (1, "accepted", 18), (6, "submitted", 5), (11, "accepted", 30),
    (15, "rejected", 25), (16, "unauthorized", 7), (17, "rejected", 33),
    (18, "accepted", 12), (18, "accepted", 15), (20, "accepted", 40),
    (24, "rejected", 28), (24, "accepted", 35),
]  # fmt: skip


def plain(text: str) -> str:
    decomposed = unicodedata.normalize("NFD", text)
    return "".join(c for c in decomposed if not unicodedata.combining(c)).lower().strip()


def director_email(director: str, index: int) -> str:
    """Same rule as the prototype: initial + second-to-last word + position."""
    words = [w for w in "".join(c for c in plain(director) if c.isalpha() or c == " ").split(" ") if w]
    surname = words[-2] if len(words) >= 2 else words[-1]
    return f"{words[0][0]}{surname}{index}@unal.edu.co"


def at_bogota(day: date, hour: int = 10, minute: int = 15) -> datetime:
    return datetime.combine(day, time(hour, minute), tzinfo=BOGOTA)


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    unknown = [arg for arg in args if arg != "--if-empty"]
    if unknown:
        print(f"Opción desconocida: {' '.join(unknown)}. Uso: python -m seeds.demo [--if-empty]", file=sys.stderr)
        return 2
    conninfo = os.environ.get("DATABASE_URL", "").strip()
    if not conninfo:
        print("DATABASE_URL no está definida.", file=sys.stderr)
        return 2
    today = datetime.now(BOGOTA).date()
    current, previous = term_of(today), previous_term(term_of(today))
    with psycopg.connect(conninfo, row_factory=dict_row) as conn, conn.transaction():
        if conn.execute("SELECT count(*) AS n FROM seedbed").fetchone()["n"]:
            print("La base ya tiene fichas: no cargo datos de demostración. Para empezar de cero: docker compose down -v")
            return 0 if "--if-empty" in args else 1
        seedbeds = load_seedbeds(conn, today)
        submissions = plan_applications(seedbeds, today)
        current_calls = load_calls(conn, seedbeds, submissions, today, current)
        previous_calls = load_previous_calls(conn, seedbeds, submissions, previous)
        load_applications(conn, submissions, current_calls, previous_calls)
    print(f"Datos de demostración cargados: {len(seedbeds)} fichas y {len(submissions)} postulaciones ({current} y {previous}).")
    return 0


def load_seedbeds(conn: psycopg.Connection, today: date) -> list[dict[str, Any]]:
    seedbeds = []
    for index, raw in enumerate(DATA["seedbeds"]):
        email = raw.get("director_email") or director_email(raw["director_name"], index)
        name = raw["director_name"] if raw["director_name"].startswith("Dr") else f"Prof. {raw['director_name']}"
        updated = at_bogota(today - timedelta(days=raw["days_since_update"]), 9, 0)
        director_id = conn.execute(
            "INSERT INTO app_user (email, full_name, role, created_at) VALUES (%s, %s, 'director', %s) RETURNING id",
            (email, name, updated - timedelta(days=60)),
        ).fetchone()["id"]
        contact = raw.get("contact") or {}
        seedbed_id = conn.execute(
            """
            INSERT INTO seedbed (name, area, research_group, presentation, requirements, director_name,
                                 director_email, director_id, record_status, verified_at, updated_at, created_at,
                                 phone, phone_public, whatsapp, whatsapp_public)
            VALUES (%(name)s, %(area)s, %(group)s, %(presentation)s, %(requirements)s, %(director_name)s,
                    %(email)s, %(director_id)s, %(status)s, %(verified_at)s, %(updated)s, %(created)s,
                    %(phone)s, %(phone_public)s, %(whatsapp)s, %(whatsapp_public)s)
            RETURNING id
            """,
            {
                "name": raw["name"],
                "area": raw["area"],
                "group": RESEARCH_GROUP,
                "presentation": raw["presentation"] or None,
                "requirements": raw["requirements"] or None,
                "director_name": name,
                "email": email,
                "director_id": director_id,
                "status": "verified" if raw["verified"] else "preloaded",
                "verified_at": updated if raw["verified"] else None,
                "updated": updated,
                "created": updated - timedelta(days=60),
                # The prototype published every number its directors registered.
                "phone": contact.get("phone"),
                "phone_public": contact.get("phone") is not None,
                "whatsapp": contact.get("whatsapp"),
                "whatsapp_public": contact.get("whatsapp") is not None,
            },
        ).fetchone()["id"]
        if raw["research_line"]:
            conn.execute("INSERT INTO research_line (seedbed_id, name) VALUES (%s, %s)", (seedbed_id, raw["research_line"]))
        seedbeds.append({"id": seedbed_id, "director_id": director_id, **raw})
    return seedbeds


def plan_applications(seedbeds: list[dict[str, Any]], today: date) -> list[dict[str, Any]]:
    plan = [
        {"seedbed": index, "status": status, "days_ago": days, "term": "current"}
        for index, status, days in CURRENT_APPLICATIONS
    ]
    for i in range(15):  # previous term, as in the prototype
        plan.append({"seedbed": (i * 3 + 1) % len(seedbeds), "status": "rejected" if i % 3 == 0 else "accepted", "days_ago": 150 + i * 4, "term": "previous"})
    for n, item in enumerate(plan, start=1):
        student = DATA["students"][(n - 1) % len(DATA["students"])]
        item.update(
            submitted_at=at_bogota(today - timedelta(days=item["days_ago"])),
            student_name=student,
            student_email=f"{plain(student).replace(' ', '.')}@unal.edu.co",
            program=DATA["programs"][n % len(DATA["programs"])],
            semester=3 + n % 6,
            availability=AVAILABILITY[n % 3],
        )
    return sorted(plan, key=lambda item: item["submitted_at"])


def load_calls(conn, seedbeds, submissions, today: date, term: str) -> dict[int, Any]:
    """One call per seedbed in the current term. A closed call closes after its last application."""
    calls = {}
    for index, seedbed in enumerate(seedbeds):
        call = seedbed["call"]
        received = [item["submitted_at"] for item in submissions if item["term"] == "current" and item["seedbed"] == index]
        closes_on = today + timedelta(days=call["closes_in_days"])
        if received and not call["open"]:
            closes_on = min(max(closes_on, max(received).date() + timedelta(days=1)), today - timedelta(days=1))
        opened_at = min([at_bogota(today - timedelta(days=45), 8, 0)] + [r - timedelta(days=5) for r in received])
        is_open = call["open"]
        calls[index] = conn.execute(
            """
            INSERT INTO open_call (seedbed_id, term, status, closes_on, seats, opened_at, closed_at)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            RETURNING id
            """,
            (
                seedbed["id"],
                term,
                "open" if is_open else "closed",
                closes_on,
                call["seats"],
                opened_at,
                None if is_open else at_bogota(closes_on, 23, 59),
            ),
        ).fetchone()["id"]
    return calls


def load_previous_calls(conn, seedbeds, submissions, term) -> dict[int, Any]:
    calls = {}
    for item in submissions:
        if item["term"] != "previous" or item["seedbed"] in calls:
            continue
        closes_on = (item["submitted_at"] + timedelta(days=10)).date()
        calls[item["seedbed"]] = conn.execute(
            """
            INSERT INTO open_call (seedbed_id, term, status, closes_on, seats, opened_at, closed_at)
            VALUES (%s, %s, 'closed', %s, 3, %s, %s)
            RETURNING id
            """,
            (seedbeds[item["seedbed"]]["id"], term, closes_on, item["submitted_at"] - timedelta(days=20), at_bogota(closes_on, 23, 59)),
        ).fetchone()["id"]
    for item in submissions:
        item["director_id"] = seedbeds[item["seedbed"]]["director_id"]
    return calls


def load_applications(conn, submissions, current_calls, previous_calls) -> None:
    for item in submissions:
        submitted = item["submitted_at"]
        unauthorized = item["status"] == "unauthorized"
        student_id = conn.execute(
            """
            INSERT INTO app_user (email, full_name, program, semester, role, adult_declared_at, created_at)
            VALUES (%s, %s, %s, %s, 'student', %s, %s)
            RETURNING id
            """,
            (item["student_email"], item["student_name"], item["program"], item["semester"],
             submitted - timedelta(hours=2), submitted - timedelta(hours=2)),
        ).fetchone()["id"]
        granted = submitted + timedelta(hours=1) if unauthorized else submitted - timedelta(hours=1)
        consent_id = conn.execute(
            "INSERT INTO consent (user_id, purpose, notice_version, granted_at) VALUES (%s, 'application', 'v1.0', %s) RETURNING id",
            (student_id, granted),
        ).fetchone()["id"]
        # The unauthorized one never reached the director: it shows as withdrawn.
        status = "withdrawn" if unauthorized else item["status"]
        decided = status in ("accepted", "rejected")
        calls = current_calls if item["term"] == "current" else previous_calls
        conn.execute(
            """
            INSERT INTO application (number, call_id, student_id, consent_id, availability, motivation, status,
                                     submitted_at, decided_at, decided_by, status_changed_at)
            VALUES (next_application_number(%s::integer), %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (
                submitted.year,
                calls[item["seedbed"]],
                student_id,
                consent_id,
                item["availability"],
                MESSAGE,
                status,
                submitted,
                submitted + timedelta(days=2) if decided else None,
                item["director_id"] if decided else None,
                submitted + timedelta(days=2) if decided else submitted,
            ),
        )


if __name__ == "__main__":
    sys.exit(main())
