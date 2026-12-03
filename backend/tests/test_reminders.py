"""Phase 11: the reminder of an unanswered application (HU-22)."""

from dataclasses import replace
from datetime import timedelta

import pytest

from app.container import build_container
from app.modules.notifications.worker import build_tasks
from tests.factories import VALID_FORM, insert_application, insert_call, make_director, make_student, sign_in


@pytest.fixture
def setting(app, conn):
    """An application just sent by a student."""
    director = make_director(conn, name="Robótica Móvil")
    call = insert_call(conn, director["seedbed_id"])
    student = make_student(conn, consent=True, email="ana.perez@unal.edu.co")
    response = sign_in(app.test_client(), student["id"]).post(f"/api/v1/calls/{call}/applications", json=VALID_FORM)
    return {"director": director, "student": student, "application": response.get_json()}


@pytest.fixture
def remind(app, clock):
    def _remind(after=timedelta()):
        clock.set(clock.now() + after)
        return app.extensions["atlas"].applications.enqueue_pending_reminders(clock.now())

    return _remind


def _emails(conn):
    return conn.execute(
        "SELECT recipient, purpose, payload, status FROM outbox_email WHERE template = 'application_pending'"
    ).fetchall()


FIVE_DAYS = timedelta(days=5)
MOMENT = timedelta(seconds=1)


def test_hu22_after_five_days_without_an_answer_the_student_gets_a_reminder(conn, setting, remind):
    assert remind(FIVE_DAYS) == 0, "not yet: exactly five days"
    assert remind(MOMENT) == 1

    (email,) = _emails(conn)
    assert (email["recipient"], email["purpose"], email["status"]) == ("ana.perez@unal.edu.co", "application", "pending")
    assert email["payload"] == {
        "application_id": setting["application"]["id"],
        "seedbed_name": "Robótica Móvil",
        "number": setting["application"]["number"],
        "link": "https://atlas.test/mi-cuenta?tab=postulaciones",
    }


def test_hu22_an_application_under_review_also_gets_it(app, conn, setting, remind):
    sign_in(app.test_client(), setting["director"]["id"]).post(f"/api/v1/applications/{setting['application']['id']}/review")

    assert remind(FIVE_DAYS + MOMENT) == 1


def test_hu22_only_one_reminder_per_application(conn, setting, remind):
    assert [remind(FIVE_DAYS + MOMENT), remind(), remind(timedelta(days=30))] == [1, 0, 0]
    assert len(_emails(conn)) == 1


@pytest.mark.parametrize("decision", ["accepted", "rejected"])
def test_hu22_if_the_director_already_answered_there_is_no_reminder(app, conn, setting, remind, decision):
    sign_in(app.test_client(), setting["director"]["id"]).post(
        f"/api/v1/applications/{setting['application']['id']}/decision", json={"decision": decision}
    )

    assert remind(FIVE_DAYS + MOMENT) == 0
    assert _emails(conn) == []


def test_hu22_a_decision_before_the_send_cancels_the_queued_reminder(app, conn, setting, remind):
    remind(FIVE_DAYS + MOMENT)

    sign_in(app.test_client(), setting["director"]["id"]).post(
        f"/api/v1/applications/{setting['application']['id']}/decision", json={"decision": "rejected"}
    )

    assert [email["status"] for email in _emails(conn)] == ["cancelled"]
    decided = conn.execute("SELECT status FROM outbox_email WHERE template = 'application_decided'").fetchone()
    assert decided["status"] == "pending", "the result still goes out"


def test_hu22_withdrawing_before_the_send_cancels_the_queued_reminder(app, conn, setting, remind):
    remind(FIVE_DAYS + MOMENT)

    sign_in(app.test_client(), setting["student"]["id"]).post(
        f"/api/v1/me/consents/{setting['student']['consent_id']}/revocation"
    )

    assert [email["status"] for email in _emails(conn)] == ["cancelled"]


def test_hu22_it_is_about_the_application_and_needs_no_notices_authorization(conn, setting, remind):
    assert conn.execute("SELECT count(*) AS n FROM consent WHERE purpose = 'notices'").fetchone()["n"] == 0

    remind(FIVE_DAYS + MOMENT)

    assert _emails(conn)[0]["purpose"] == "application"


def test_hu22_the_number_of_days_is_configurable(config, db, conn, clock, setting):
    services = build_container(replace(config, application_reminder_days=2), db, clock)

    assert services.applications.enqueue_pending_reminders(clock.now() + timedelta(days=2) + MOMENT) == 1


def test_hu22_a_deleted_profile_gets_nothing(app, conn, setting, remind):
    sign_in(app.test_client(), setting["student"]["id"]).delete("/api/v1/me")

    remind(FIVE_DAYS + MOMENT)

    assert _emails(conn) == []


def test_hu22_covers_every_overdue_application_in_one_pass(conn, clock, remind):
    for days in (6, 7, 30):
        insert_application(conn, submitted_at=clock.now() - timedelta(days=days))
    insert_application(conn, submitted_at=clock.now() - timedelta(days=1))

    assert remind() == 3


def test_hu22_the_worker_runs_it_every_hour(app, conn, setting, clock):
    services = app.extensions["atlas"]
    (task,) = build_tasks(services)
    clock.set(clock.now() + FIVE_DAYS + MOMENT)

    task.action()

    assert task.every_seconds == 3600
    assert len(_emails(conn)) == 1
