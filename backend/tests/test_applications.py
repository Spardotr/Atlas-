"""Phase 4: applications (HU-17, HU-18, HU-19, HU-21)."""

import re
from datetime import date, datetime

import pytest

from app.modules.applications.service import FORM_FIELDS
from app.modules.notifications.senders.console import ConsoleSender
from app.modules.notifications.service import OutboxDispatcher, RecipientPolicy
from app.modules.notifications.templates import TEMPLATES
from app.shared.clock import BOGOTA
from tests.factories import (
    VALID_FORM,
    insert_application,
    insert_call,
    make_director,
    make_student,
    sign_in,
)


@pytest.fixture
def setting(conn):
    """A director with an open call and a student ready to apply."""
    director = make_director(conn, name="Robótica Móvil")
    call = insert_call(conn, director["seedbed_id"], seats=2)
    student = make_student(conn, consent=True, email="valentina.rojas@unal.edu.co")
    return {"director": director, "call": call, "student": student}


def _submit(app, setting, **changes):
    client = sign_in(app.test_client(), setting["student"]["id"])
    return client.post(f"/api/v1/calls/{setting['call']}/applications", json={**VALID_FORM, **changes})


def _outbox(conn, template):
    return conn.execute(
        "SELECT recipient, payload FROM outbox_email WHERE template = %s ORDER BY created_at", (template,)
    ).fetchall()


# HU-17 -----------------------------------------------------------------------------------------


def test_hu17_submission_answers_with_a_number(app, setting):
    response = _submit(app, setting)

    assert response.status_code == 201
    body = response.get_json()
    assert body["message"] == "Postulación enviada"
    assert re.fullmatch(r"ATL-2026-\d{4}", body["number"])
    assert body["seedbed"]["name"] == "Robótica Móvil"


def test_hu17_numbers_are_consecutive_within_the_year(app, conn, setting):
    other = make_student(conn, consent=True)
    first = _submit(app, setting).get_json()["number"]
    second = sign_in(app.test_client(), other["id"]).post(
        f"/api/v1/calls/{setting['call']}/applications", json=VALID_FORM
    ).get_json()["number"]

    assert int(second[-4:]) == int(first[-4:]) + 1


@pytest.mark.parametrize("field", ["full_name", "program", "semester", "availability"])
def test_hu17_empty_required_field_returns_422_and_saves_nothing(app, conn, setting, field):
    response = _submit(app, setting, **{field: ""})

    assert response.status_code == 422
    assert response.get_json()["field"] == field
    assert conn.execute("SELECT count(*) AS n FROM application").fetchone()["n"] == 0
    assert conn.execute(
        "SELECT program FROM app_user WHERE id = %s", (setting["student"]["id"],)
    ).fetchone()["program"] is None


def test_hu17_message_is_limited_to_500_characters(app, setting):
    too_long = _submit(app, setting, motivation="a" * 501)
    assert too_long.status_code == 422
    assert too_long.get_json()["field"] == "motivation"

    assert _submit(app, setting, motivation="a" * 500).status_code == 201


def test_hu17_form_has_no_sensitive_fields(app, setting):
    assert set(FORM_FIELDS) == {"full_name", "program", "semester", "availability", "motivation"}

    response = _submit(app, setting, health_condition="ninguna")

    assert response.status_code == 422
    assert response.get_json()["field"] == "health_condition"


def test_hu17_rejects_duplicate_application(app, conn, setting):
    assert _submit(app, setting).status_code == 201

    response = _submit(app, setting)

    assert response.status_code == 409
    assert response.get_json()["code"] == "already_applied"
    assert conn.execute("SELECT count(*) AS n FROM application").fetchone()["n"] == 1


@pytest.mark.parametrize("previous_status", ["withdrawn", "rejected"])
def test_hu17_student_may_apply_again_after_withdrawal_or_rejection(app, conn, setting, previous_status):
    insert_application(
        conn,
        call_id=setting["call"],
        student_id=setting["student"]["id"],
        consent_id=setting["student"]["consent_id"],
        status=previous_status,
        decided_at="2026-11-10T10:00:00-05:00" if previous_status == "rejected" else None,
        decided_by=setting["director"]["id"] if previous_status == "rejected" else None,
    )

    assert _submit(app, setting).status_code == 201


def test_hu17_only_students_apply(app, setting):
    path = f"/api/v1/calls/{setting['call']}/applications"

    assert sign_in(app.test_client(), setting["director"]["id"]).post(path, json=VALID_FORM).status_code == 403
    assert app.test_client().post(path, json=VALID_FORM).status_code == 401


# HU-18 -----------------------------------------------------------------------------------------


def test_hu18_director_email_is_queued_with_the_link(app, conn, setting):
    application_id = _submit(app, setting).get_json()["id"]

    emails = _outbox(conn, "new_application")
    assert len(emails) == 1
    assert emails[0]["recipient"] == setting["director"]["email"]
    assert emails[0]["payload"]["link"] == f"https://atlas.test/director/postulaciones/{application_id}"


def test_hu18_director_email_has_no_personal_data_of_the_student(app, conn, setting):
    _submit(app, setting)

    payload = _outbox(conn, "new_application")[0]["payload"]
    message = TEMPLATES["new_application"](payload)
    text = f"{payload} {message.subject} {message.text_body}"
    for personal in ("Valentina", "Rojas", "valentina.rojas@unal.edu.co", VALID_FORM["program"], VALID_FORM["motivation"]):
        assert personal not in text


def test_hu18_rejected_submission_queues_no_email(app, conn, setting):
    _submit(app, setting, availability="")

    assert _outbox(conn, "new_application") == []


def test_hu18_worker_sends_the_email_on_its_next_pass(app, db, clock, conn, setting):
    _submit(app, setting)
    sender = ConsoleSender()
    worker = OutboxDispatcher(
        db, clock, sender, TEMPLATES, recipients=RecipientPolicy(allow_all=True), notices_allowed=lambda email: True
    )

    assert worker.dispatch_pending() == 1
    (email,) = sender.sent
    assert email.recipient == setting["director"]["email"]
    assert "Valentina" not in email.message.text_body + email.message.html_body


# HU-19 -----------------------------------------------------------------------------------------


def test_hu19_director_sees_only_the_form_data(app, setting):
    application_id = _submit(app, setting).get_json()["id"]
    client = sign_in(app.test_client(), setting["director"]["id"])

    detail = client.get(f"/api/v1/applications/{application_id}").get_json()
    inbox = client.get(f"/api/v1/seedbeds/{setting['director']['seedbed_id']}/applications").get_json()["items"]

    assert detail["form"] == {
        "full_name": "Valentina Rojas",
        "program": VALID_FORM["program"],
        "semester": 5,
        "availability": VALID_FORM["availability"],
        "motivation": VALID_FORM["motivation"],
    }
    assert [item["id"] for item in inbox] == [application_id]
    for body in (detail, inbox):
        assert "valentina.rojas@unal.edu.co" not in str(body)
        assert "student_id" not in str(body)


def test_hu19_director_cannot_open_applications_of_other_seedbeds(app, conn, setting):
    application_id = _submit(app, setting).get_json()["id"]
    other = make_director(conn)
    detail = f"/api/v1/applications/{application_id}"
    inbox = f"/api/v1/seedbeds/{setting['director']['seedbed_id']}/applications"
    decision = f"/api/v1/applications/{application_id}/decision"

    for user in (other, setting["student"]):
        client = sign_in(app.test_client(), user["id"])
        assert client.get(detail).status_code == 403
        assert client.get(inbox).status_code == 403
        assert client.post(decision, json={"decision": "accepted"}).status_code == 403
    assert app.test_client().get(detail).status_code == 401


def test_hu19_atlas_never_decides_or_ranks_by_itself(app, conn, clock, setting):
    later = make_student(conn, consent=True)
    first_id = _submit(app, setting).get_json()["id"]
    clock.set(datetime(2026, 11, 19, 12, 0, tzinfo=BOGOTA))
    second_id = sign_in(app.test_client(), later["id"]).post(
        f"/api/v1/calls/{setting['call']}/applications", json={**VALID_FORM, "semester": 9}
    ).get_json()["id"]

    clock.set(datetime(2026, 12, 20, 9, 0, tzinfo=BOGOTA))  # the call already closed by date
    inbox = sign_in(app.test_client(), setting["director"]["id"]).get(
        f"/api/v1/seedbeds/{setting['director']['seedbed_id']}/applications"
    ).get_json()["items"]

    assert [item["id"] for item in inbox] == [first_id, second_id], "order of arrival, not a ranking"
    assert {item["status"] for item in inbox} == {"submitted"}


def test_hu19_decision_is_recorded_with_date_time_and_audit(app, conn, clock, setting):
    application_id = _submit(app, setting).get_json()["id"]

    response = sign_in(app.test_client(), setting["director"]["id"]).post(
        f"/api/v1/applications/{application_id}/decision", json={"decision": "accepted"}
    )

    assert response.status_code == 200
    assert response.get_json()["status"] == "accepted"
    row = conn.execute("SELECT decided_at, decided_by FROM application WHERE id = %s", (application_id,)).fetchone()
    assert row["decided_at"] == clock.now()
    assert row["decided_by"] == setting["director"]["id"]
    audit = conn.execute(
        "SELECT actor_id, action, detail, occurred_at FROM audit_event WHERE entity_id = %s", (application_id,)
    ).fetchone()
    assert audit == {
        "actor_id": setting["director"]["id"],
        "action": "application_decided",
        "detail": {"decision": "accepted"},
        "occurred_at": clock.now(),
    }


def test_hu19_cannot_decide_twice(app, setting):
    application_id = _submit(app, setting).get_json()["id"]
    client = sign_in(app.test_client(), setting["director"]["id"])
    path = f"/api/v1/applications/{application_id}/decision"

    assert client.post(path, json={"decision": "rejected"}).status_code == 200
    assert client.post(path, json={"decision": "accepted"}).status_code == 409


def test_hu19_cannot_accept_beyond_the_seats(app, conn, setting):
    for _ in range(2):
        insert_application(
            conn,
            call_id=setting["call"],
            status="accepted",
            decided_at="2026-11-10T10:00:00-05:00",
            decided_by=setting["director"]["id"],
        )
    application_id = _submit(app, setting).get_json()["id"]

    response = sign_in(app.test_client(), setting["director"]["id"]).post(
        f"/api/v1/applications/{application_id}/decision", json={"decision": "accepted"}
    )

    assert response.status_code == 409
    assert response.get_json()["code"] == "no_seats"


# HU-21 -----------------------------------------------------------------------------------------


def test_hu21_student_gets_an_email_with_the_result(app, conn, setting):
    application = _submit(app, setting).get_json()
    sign_in(app.test_client(), setting["director"]["id"]).post(
        f"/api/v1/applications/{application['id']}/decision", json={"decision": "rejected"}
    )

    emails = _outbox(conn, "application_decided")
    assert len(emails) == 1
    assert emails[0]["recipient"] == "valentina.rojas@unal.edu.co"
    message = TEMPLATES["application_decided"](emails[0]["payload"])
    assert application["number"] in message.text_body
    assert "no fue aceptada" in message.text_body


def test_hu21_student_sees_the_same_result_in_atlas(app, setting):
    application = _submit(app, setting).get_json()
    sign_in(app.test_client(), setting["director"]["id"]).post(
        f"/api/v1/applications/{application['id']}/decision", json={"decision": "accepted"}
    )

    mine = sign_in(app.test_client(), setting["student"]["id"]).get("/api/v1/me/applications").get_json()["items"]

    assert [(item["number"], item["status"]) for item in mine] == [(application["number"], "accepted")]
    assert mine[0]["seedbed"]["name"] == "Robótica Móvil"
    assert mine[0]["decided_at"] is not None


def test_hu21_list_is_only_for_students(client, conn):
    director = make_director(conn)

    assert sign_in(client, director["id"]).get("/api/v1/me/applications").status_code == 403
