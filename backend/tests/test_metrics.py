"""Phase 6: indicators (HU-24, HU-25, HU-26)."""

import pytest

from tests.factories import (
    insert_application,
    insert_call,
    insert_consent,
    insert_seedbed,
    insert_user,
    make_director,
    make_student,
    make_vice_dean,
    sign_in,
)

PERSONAL_COLUMNS = {"email", "full_name", "name", "director_name", "director_email", "recipient", "phone", "whatsapp", "motivation", "availability"}


def _applications(conn, term, count, *, authorized=True):
    seedbed = insert_seedbed(conn)
    call = insert_call(conn, seedbed, term=term, status="closed", closed_at="2026-11-01T10:00:00-05:00")
    for _ in range(count):
        student = insert_user(conn, full_name="Estudiante Demo")
        # An unauthorized application: its consent was granted after it was submitted.
        granted = "2026-11-10T10:00:00-05:00" if authorized else "2026-11-12T10:00:00-05:00"
        consent = insert_consent(conn, student, granted_at=granted)
        insert_application(conn, call_id=call, student_id=student, consent_id=consent, submitted_at="2026-11-11T10:00:00-05:00")


def _metrics(app, conn):
    vice_dean = make_vice_dean(conn)
    response = sign_in(app.test_client(), vice_dean["id"]).get("/api/v1/metrics")
    assert response.status_code == 200
    return response.get_json()


# HU-24 -----------------------------------------------------------------------------------------


def test_hu24_compares_current_and_previous_term(app, conn):
    _applications(conn, "2026-2", 13)
    _applications(conn, "2026-1", 10)
    _applications(conn, "2025-2", 40)

    growth = _metrics(app, conn)["application_growth"]

    assert (growth["current_term"], growth["previous_term"]) == ("2026-2", "2026-1")
    assert (growth["current"], growth["previous"], growth["variation_pct"]) == (13, 10, 30.0)
    assert growth["below_goal"] is False


def test_hu24_variation_under_30_percent_is_below_goal(app, conn):
    _applications(conn, "2026-2", 12)
    _applications(conn, "2026-1", 10)

    growth = _metrics(app, conn)["application_growth"]

    assert growth["variation_pct"] == 20.0
    assert growth["below_goal"] is True


def test_hu24_reports_never_show_names_or_emails(app, conn):
    student = make_student(conn, consent=True, full_name="Valentina Rojas", email="valentina.rojas@unal.edu.co")
    director = make_director(conn, director_name="Martín Salcedo")
    call = insert_call(conn, director["seedbed_id"])
    insert_application(conn, call_id=call, student_id=student["id"], consent_id=student["consent_id"])

    text = str(_metrics(app, conn))

    for personal in ("Valentina", "valentina.rojas@unal.edu.co", "Martín", director["email"]):
        assert personal not in text
    columns = conn.execute(
        "SELECT column_name FROM information_schema.columns WHERE table_schema = 'analytics'"
    ).fetchall()
    assert not {row["column_name"] for row in columns} & PERSONAL_COLUMNS


# HU-25 -----------------------------------------------------------------------------------------


def test_hu25_shows_verified_percentage_against_the_85_goal(app, conn):
    for _ in range(6):
        insert_seedbed(conn, record_status="verified", verified_at="2026-10-01T10:00:00-05:00")
    for _ in range(2):
        insert_seedbed(conn)

    records = _metrics(app, conn)["verified_records"]

    assert (records["total"], records["verified"], records["verified_pct"]) == (8, 6, 75.0)
    assert (records["goal_pct"], records["meets_goal"]) == (85.0, False)


def test_hu25_counts_records_without_updates_for_six_months(app, conn):
    insert_seedbed(conn, updated_at="2026-04-01T10:00:00-05:00")  # more than six months before 2026-11-19
    insert_seedbed(conn, updated_at="2026-05-01T10:00:00-05:00")
    insert_seedbed(conn, updated_at="2026-06-01T10:00:00-05:00")  # less than six months

    assert _metrics(app, conn)["verified_records"]["stale_count"] == 2


# HU-26 -----------------------------------------------------------------------------------------


def test_hu26_shows_authorized_percentage_against_the_100_goal(app, conn):
    _applications(conn, "2026-2", 4)

    authorized = _metrics(app, conn)["authorized_applications"]

    assert (authorized["authorized_pct"], authorized["goal_pct"]) == (100.0, 100.0)
    assert (authorized["unauthorized_count"], authorized["alert"]) == (0, False)


def test_hu26_applications_without_authorization_raise_the_alert_with_the_count(app, conn):
    _applications(conn, "2026-2", 3)
    _applications(conn, "2026-2", 1, authorized=False)
    _applications(conn, "2026-1", 2, authorized=False)  # earlier terms are not part of this indicator

    authorized = _metrics(app, conn)["authorized_applications"]

    assert authorized["term"] == "2026-2"
    assert (authorized["total"], authorized["authorized"], authorized["authorized_pct"]) == (4, 3, 75.0)
    assert (authorized["unauthorized_count"], authorized["alert"]) == (1, True)


# Permissions -----------------------------------------------------------------------------------


@pytest.mark.parametrize("role", ["student", "director"])
def test_indicators_are_only_for_the_vice_dean(app, conn, role):
    user = make_student(conn) if role == "student" else make_director(conn)

    assert sign_in(app.test_client(), user["id"]).get("/api/v1/metrics").status_code == 403
    assert app.test_client().get("/api/v1/metrics").status_code == 401
