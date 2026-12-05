"""Phases 6 and 10: indicators (HU-24 to HU-27)."""

from datetime import date, datetime, timedelta, timezone

import pytest

from app.modules.metrics.service import last_months
from app.shared.clock import BOGOTA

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
    found = conn.execute("SELECT id FROM app_user WHERE role = 'vice_dean'").fetchone()
    vice_dean = found or make_vice_dean(conn)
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


# HU-27 -----------------------------------------------------------------------------------------
# The view compares with the database's now(), so these tests work around the real date.

HOURS_48 = timedelta(hours=48)


@pytest.fixture
def today(clock):
    clock.set(datetime.now(BOGOTA))
    return clock.now()


def _application(conn, submitted_at, status="submitted", changed_at=None):
    """Answered or withdrawn at `changed_at`."""
    values = {"submitted_at": submitted_at, "status": status, "status_changed_at": changed_at or submitted_at}
    if status in ("accepted", "rejected"):
        values |= {"decided_at": changed_at, "decided_by": insert_user(conn)}
    insert_application(conn, **values)


def _response_time(app, conn, submitted_at):
    """The month of `submitted_at` in the dashboard."""
    block = _metrics(app, conn)["response_time"]
    month = submitted_at.astimezone(BOGOTA).strftime("%Y-%m")
    return next(item for item in block["months"] if item["month"] == month)


def test_hu27_shows_the_monthly_percentage_against_the_90_goal(app, conn, today):
    sent = today - timedelta(days=20)
    for hours in (1, 24, 47):
        _application(conn, sent, "accepted", sent + timedelta(hours=hours))
    _application(conn, sent, "rejected", sent + timedelta(hours=49))

    assert _metrics(app, conn)["response_time"]["goal_pct"] == 90
    month = _response_time(app, conn, sent)
    assert (month["measured"], month["on_time_pct"], month["late_pct"]) == (4, 75.0, 25.0)


def test_hu27_the_limit_is_48_hours_to_the_second(app, conn, today):
    sent = today - timedelta(days=20)
    _application(conn, sent, "accepted", sent + HOURS_48)
    assert _response_time(app, conn, sent)["on_time_pct"] == 100.0

    _application(conn, sent, "accepted", sent + HOURS_48 + timedelta(seconds=1))
    assert _response_time(app, conn, sent)["on_time_pct"] == 50.0


@pytest.mark.parametrize("status", ["submitted", "in_review"])
def test_hu27_undecided_after_48_hours_is_late(app, conn, today, status):
    sent = today - timedelta(hours=49)
    _application(conn, sent, status)

    month = _response_time(app, conn, sent)
    assert (month["measured"], month["late_pct"]) == (1, 100.0)


def test_hu27_withdrawn_after_48_hours_is_late_and_before_is_not_measured(app, conn, today):
    sent = today - timedelta(days=20)
    _application(conn, sent, "withdrawn", sent + timedelta(hours=10))
    assert _response_time(app, conn, sent)["measured"] == 0

    _application(conn, sent, "withdrawn", sent + timedelta(hours=60))
    month = _response_time(app, conn, sent)
    assert (month["measured"], month["late_pct"]) == (1, 100.0)


def test_hu27_applications_under_48_hours_old_are_not_measured(app, conn, today):
    sent = today - timedelta(hours=47)
    _application(conn, sent, "in_review")

    assert _response_time(app, conn, sent)["measured"] == 0


@pytest.mark.parametrize(("late", "alert"), [(3, False), (4, True)])
def test_hu27_more_than_15_percent_late_raises_kri_1(app, conn, today, late, alert):
    sent = today - timedelta(days=20)
    for index in range(20):
        hours = 72 if index < late else 5
        _application(conn, sent, "accepted", sent + timedelta(hours=hours))

    month = _response_time(app, conn, sent)
    assert month["late_pct"] == late * 5.0  # 15.0 % is not more than 15 %
    assert month["kri1_alert"] is alert


def test_hu27_a_month_without_measured_applications_has_no_percentage(app, conn, today):
    months = _metrics(app, conn)["response_time"]["months"]

    assert len(months) == 6
    assert {(m["on_time_pct"], m["late_pct"], m["measured"], m["kri1_alert"]) for m in months} == {(None, None, 0, False)}
    assert months[-1]["month"] == today.strftime("%Y-%m")


def test_hu27_months_follow_the_bogota_calendar(conn, today):
    """11 p. m. of the last day of a month in Bogotá is already the next month in UTC."""
    first_day = today.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    sent = first_day - timedelta(hours=1)
    assert sent.astimezone(timezone.utc).month == first_day.month
    _application(conn, sent, "accepted", sent + timedelta(hours=1))

    rows = conn.execute("SELECT month FROM analytics.application_response_time").fetchall()

    assert [row["month"] for row in rows] == [sent.date().replace(day=1)]


def test_hu27_last_months_cross_the_year():
    assert last_months(date(2027, 2, 14), 4) == [date(2026, 11, 1), date(2026, 12, 1), date(2027, 1, 1), date(2027, 2, 1)]


def test_hu27_never_shows_names_or_emails(app, conn, today):
    columns = conn.execute(
        "SELECT column_name FROM information_schema.columns "
        "WHERE table_schema = 'analytics' AND table_name = 'application_response_time'"
    ).fetchall()

    assert {c["column_name"] for c in columns} == {"month", "on_time", "late", "measured"}

def test_kind_research_groups_do_not_count_in_the_verified_records_indicator(app, conn):
    insert_seedbed(conn, record_status="verified", verified_at="2026-10-01T10:00:00-05:00")
    insert_seedbed(conn)
    for _ in range(5):
        insert_seedbed(conn, kind="research_group")

    records = _metrics(app, conn)["verified_records"]

    assert (records["total"], records["verified"]) == (2, 1)
