"""Integrity rules enforced by the database itself (001_initial_schema.sql)."""

import pytest
from psycopg import errors

from tests.factories import (
    insert_application,
    insert_call,
    insert_consent,
    insert_row,
    insert_seedbed,
    insert_user,
)


def _change_log(conn, entity, entity_id):
    return conn.execute(
        """
        SELECT operation, field, old_value, new_value
        FROM change_log
        WHERE entity = %s AND entity_id = %s
        ORDER BY id
        """,
        (entity, entity_id),
    ).fetchall()


def test_a_seedbed_has_at_most_one_open_call(conn):
    seedbed = insert_seedbed(conn)
    insert_call(conn, seedbed)

    with pytest.raises(errors.UniqueViolation), conn.transaction():
        insert_call(conn, seedbed)


def test_a_seedbed_can_open_a_new_call_after_closing_the_previous_one(conn):
    seedbed = insert_seedbed(conn)
    first = insert_call(conn, seedbed)
    conn.execute("UPDATE open_call SET status = 'closed', closed_at = now() WHERE id = %s", (first,))

    insert_call(conn, seedbed)


def test_a_closed_call_records_when_it_closed(conn):
    seedbed = insert_seedbed(conn)

    with pytest.raises(errors.CheckViolation), conn.transaction():
        insert_call(conn, seedbed, status="closed")


@pytest.mark.parametrize(
    "insert",
    [
        pytest.param(lambda conn: insert_user(conn, role="admin"), id="user role"),
        pytest.param(lambda conn: insert_seedbed(conn, record_status="draft"), id="record status"),
        pytest.param(lambda conn: insert_seedbed(conn, area="Astrología"), id="seedbed area"),
        pytest.param(lambda conn: insert_call(conn, insert_seedbed(conn), status="paused"), id="call status"),
        pytest.param(lambda conn: insert_call(conn, insert_seedbed(conn), term="2026-3"), id="call term"),
        pytest.param(lambda conn: insert_consent(conn, insert_user(conn), purpose="marketing"), id="consent purpose"),
        pytest.param(lambda conn: insert_application(conn, status="pending"), id="application status"),
        pytest.param(lambda conn: insert_application(conn, number="2026-0001"), id="application number"),
    ],
)
def test_closed_value_lists_reject_unknown_values(conn, insert):
    with pytest.raises(errors.CheckViolation), conn.transaction():
        insert(conn)


def test_a_verified_seedbed_records_when_it_was_verified(conn):
    with pytest.raises(errors.CheckViolation), conn.transaction():
        insert_seedbed(conn, record_status="verified")

    insert_seedbed(conn, record_status="verified", verified_at="2026-11-30T10:00:00-05:00")


def test_application_motivation_is_limited_to_500_characters(conn):
    insert_application(conn, motivation="a" * 500)

    with pytest.raises(errors.CheckViolation), conn.transaction():
        insert_application(conn, motivation="a" * 501)


def test_an_application_requires_a_consent(conn):
    with pytest.raises(errors.NotNullViolation), conn.transaction():
        insert_application(conn, consent_id=None)


def test_a_decided_application_records_who_decided_and_when(conn):
    with pytest.raises(errors.CheckViolation), conn.transaction():
        insert_application(conn, status="accepted")

    director = insert_user(conn, role="director")
    insert_application(conn, status="accepted", decided_at="2026-11-30T10:00:00-05:00", decided_by=director)


def test_user_emails_are_unique_and_lowercase(conn):
    insert_user(conn, email="estudiante@unal.edu.co")

    with pytest.raises(errors.UniqueViolation), conn.transaction():
        insert_user(conn, email="estudiante@unal.edu.co")
    with pytest.raises(errors.CheckViolation), conn.transaction():
        insert_user(conn, email="Otro@unal.edu.co")


def test_only_a_deleted_profile_may_lose_its_email(conn):
    user = insert_user(conn)

    with pytest.raises(errors.CheckViolation), conn.transaction():
        conn.execute("UPDATE app_user SET email = NULL WHERE id = %s", (user,))

    conn.execute("UPDATE app_user SET email = NULL, full_name = NULL, deleted_at = now() WHERE id = %s", (user,))


def test_consents_are_never_deleted(conn):
    consent = insert_consent(conn, insert_user(conn))

    with pytest.raises(errors.RestrictViolation), conn.transaction():
        conn.execute("DELETE FROM consent WHERE id = %s", (consent,))
    with pytest.raises(errors.RestrictViolation), conn.transaction():
        conn.execute("TRUNCATE consent CASCADE")

    conn.execute("UPDATE consent SET revoked_at = now() WHERE id = %s", (consent,))


def test_audit_events_are_append_only(conn):
    event = insert_row(conn, "audit_event", {"action": "decide", "entity": "application"})

    with pytest.raises(errors.RestrictViolation), conn.transaction():
        conn.execute("UPDATE audit_event SET action = 'other' WHERE id = %s", (event,))
    with pytest.raises(errors.RestrictViolation), conn.transaction():
        conn.execute("DELETE FROM audit_event WHERE id = %s", (event,))


def test_change_log_records_seedbed_changes_field_by_field(conn):
    seedbed = insert_seedbed(conn, presentation="Antes", requirements="Python")

    conn.execute(
        "UPDATE seedbed SET presentation = 'Después', requirements = 'Python' WHERE id = %s",
        (seedbed,),
    )

    assert _change_log(conn, "seedbed", seedbed) == [
        {"operation": "INSERT", "field": None, "old_value": None, "new_value": None},
        {"operation": "UPDATE", "field": "presentation", "old_value": "Antes", "new_value": "Después"},
    ]


def test_change_log_never_stores_personal_data_of_seedbeds(conn):
    seedbed = insert_seedbed(conn)
    director = insert_user(conn, role="director")

    conn.execute(
        """
        UPDATE seedbed
        SET director_name = 'Nombre Apellido', director_email = 'nuevo.director@unal.edu.co',
            director_id = %s, phone = '601 555 0000', whatsapp = '300 555 0000',
            extra = '{"nota": "libre"}'
        WHERE id = %s
        """,
        (director, seedbed),
    )

    assert [row["operation"] for row in _change_log(conn, "seedbed", seedbed)] == ["INSERT"]


def test_change_log_records_application_status_without_personal_data(conn):
    application = insert_application(conn, motivation="Me interesa la robótica")
    director = insert_user(conn, role="director")

    conn.execute(
        """
        UPDATE application
        SET motivation = 'Otro texto', availability = 'Más de 10 h por semana',
            status = 'rejected', decided_at = '2026-11-30T10:00:00-05:00', decided_by = %s
        WHERE id = %s
        """,
        (director, application),
    )

    changes = _change_log(conn, "application", application)
    assert [row["field"] for row in changes] == [None, "status", "decided_at"]
    assert changes[1]["old_value"] == "submitted"
    assert changes[1]["new_value"] == "rejected"


def test_change_log_records_calls(conn):
    call = insert_call(conn, insert_seedbed(conn), seats=3)

    conn.execute("UPDATE open_call SET seats = 5 WHERE id = %s", (call,))

    assert _change_log(conn, "open_call", call)[-1] == {
        "operation": "UPDATE",
        "field": "seats",
        "old_value": 3,
        "new_value": 5,
    }


def test_change_log_is_append_only(conn):
    insert_seedbed(conn)

    with pytest.raises(errors.RestrictViolation), conn.transaction():
        conn.execute("UPDATE change_log SET field = 'other'")
    with pytest.raises(errors.RestrictViolation), conn.transaction():
        conn.execute("DELETE FROM change_log")
    with pytest.raises(errors.RestrictViolation), conn.transaction():
        conn.execute("TRUNCATE change_log")


def test_unaccent_is_available_for_accent_insensitive_search(conn):
    row = conn.execute("SELECT unaccent('Robótica y Energía') AS text").fetchone()

    assert row["text"] == "Robotica y Energia"


@pytest.mark.parametrize(
    "area",
    [
        "Agroindustria y biosistemas",
        "Ambiente y recursos hídricos",
        "Procesos químicos y bioprocesos",
        "Educación y divulgación científica",
        "Gestión industrial y logística",
    ],
)
def test_migration_004_seedbed_accepts_the_five_new_areas(conn, area):
    seedbed = insert_seedbed(conn, area=area)

    assert conn.execute("SELECT area FROM seedbed WHERE id = %s", (seedbed,)).fetchone()["area"] == area


@pytest.mark.parametrize("category", ["A1", "A", "B", "C", "recognized", "not_applicable", None])
def test_migration_010_seedbed_accepts_the_minciencias_categories(conn, category):
    seedbed = insert_seedbed(conn, kind="research_group", minciencias_category=category)

    row = conn.execute("SELECT minciencias_category FROM seedbed WHERE id = %s", (seedbed,)).fetchone()
    assert row["minciencias_category"] == category


def test_migration_010_seedbed_rejects_an_unknown_minciencias_category(conn):
    with pytest.raises(errors.CheckViolation), conn.transaction():
        insert_seedbed(conn, minciencias_category="Categoría A")
