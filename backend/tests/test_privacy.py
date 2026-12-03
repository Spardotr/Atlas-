"""Phases 2 and 5: consents (TH-02, HU-16) and the data subject's rights (HU-33 to HU-36)."""

import time
from datetime import datetime

import pytest

from tests.factories import (
    VALID_FORM,
    insert_call,
    insert_consent,
    insert_row,
    make_director,
    make_student,
    sign_in,
)

CONSENT = {"purpose": "application", "notice_version": "v1.0"}


@pytest.fixture
def applied(app, conn):
    """A student with an open application to a director's seedbed."""
    director = make_director(conn)
    call = insert_call(conn, director["seedbed_id"])
    student = make_student(conn, consent=True, email="valentina.rojas@unal.edu.co")
    response = sign_in(app.test_client(), student["id"]).post(f"/api/v1/calls/{call}/applications", json=VALID_FORM)
    assert response.status_code == 201
    return {"director": director, "student": student, "application_id": response.get_json()["id"]}


# TH-02 -----------------------------------------------------------------------------------------


def test_th02_authorization_records_user_time_version_and_purpose(client, conn, clock):
    student = make_student(conn)

    response = sign_in(client, student["id"]).post("/api/v1/me/consents", json=CONSENT)

    assert response.status_code == 201
    row = conn.execute("SELECT user_id, purpose, notice_version, granted_at FROM consent").fetchone()
    assert row == {"user_id": student["id"], "purpose": "application", "notice_version": "v1.0", "granted_at": clock.now()}


def test_th02_history_of_a_user_is_retrieved_in_under_a_minute(client, conn):
    student = make_student(conn)
    for i in range(200):
        insert_consent(
            conn,
            student["id"],
            purpose="notices",
            granted_at=f"2026-01-01T00:{i // 60:02d}:{i % 60:02d}Z",
            revoked_at=f"2026-02-01T00:{i // 60:02d}:{i % 60:02d}Z",
        )

    start = time.perf_counter()
    response = sign_in(client, student["id"]).get("/api/v1/me/data")
    elapsed = time.perf_counter() - start

    assert response.status_code == 200
    assert len(response.get_json()["consents"]) == 200
    assert elapsed < 60


def test_th02_application_without_a_valid_consent_never_reaches_the_director(app, conn):
    director = make_director(conn)
    call = insert_call(conn, director["seedbed_id"])
    student = make_student(conn, consent=False)

    response = sign_in(app.test_client(), student["id"]).post(f"/api/v1/calls/{call}/applications", json=VALID_FORM)

    assert response.status_code == 409
    assert response.get_json()["code"] == "consent_required"
    assert conn.execute("SELECT count(*) AS n FROM application").fetchone()["n"] == 0
    assert conn.execute("SELECT count(*) AS n FROM outbox_email").fetchone()["n"] == 0
    inbox = sign_in(app.test_client(), director["id"]).get(f"/api/v1/seedbeds/{director['seedbed_id']}/applications")
    assert inbox.get_json()["items"] == []


# HU-16 -----------------------------------------------------------------------------------------


def test_hu16_nothing_is_authorized_until_the_student_checks_the_box(client, conn):
    student = make_student(conn)

    data = sign_in(client, student["id"]).get("/api/v1/me/data").get_json()

    assert data["consents"] == []


def test_hu16_without_the_authorization_no_form_data_is_saved(app, conn):
    call = insert_call(conn, make_director(conn)["seedbed_id"])
    student = make_student(conn, consent=False)

    sign_in(app.test_client(), student["id"]).post(f"/api/v1/calls/{call}/applications", json=VALID_FORM)

    profile = conn.execute("SELECT full_name, program, semester FROM app_user WHERE id = %s", (student["id"],)).fetchone()
    assert profile == {"full_name": None, "program": None, "semester": None}


def test_hu16_checking_the_box_records_the_authorization_once(client, conn):
    student = make_student(conn)
    client = sign_in(client, student["id"])

    first = client.post("/api/v1/me/consents", json=CONSENT)
    again = client.post("/api/v1/me/consents", json=CONSENT)

    assert (first.status_code, again.status_code) == (201, 200)
    assert first.get_json()["id"] == again.get_json()["id"]
    assert conn.execute("SELECT count(*) AS n FROM consent").fetchone()["n"] == 1


def test_hu16_authorization_must_be_for_the_current_notice(client, conn):
    student = make_student(conn)

    response = sign_in(client, student["id"]).post("/api/v1/me/consents", json={**CONSENT, "notice_version": "v0.9"})

    assert response.status_code == 422
    assert response.get_json()["field"] == "notice_version"


# HU-33 -----------------------------------------------------------------------------------------


def test_hu33_my_data_shows_personal_data_and_applications(app, applied):
    data = sign_in(app.test_client(), applied["student"]["id"]).get("/api/v1/me/data").get_json()

    assert data["profile"]["email"] == "valentina.rojas@unal.edu.co"
    assert data["profile"]["full_name"] == "Valentina Rojas"
    assert data["profile"]["program"] == VALID_FORM["program"]
    assert [item["id"] for item in data["applications"]] == [applied["application_id"]]


def test_hu33_each_authorization_shows_purpose_date_and_version(client, conn):
    student = make_student(conn, consent=True)
    insert_consent(conn, student["id"], purpose="notices", granted_at="2026-11-02T08:00:00-05:00")

    consents = sign_in(client, student["id"]).get("/api/v1/me/data").get_json()["consents"]

    assert {(c["purpose"], c["notice_version"], c["status"]) for c in consents} == {
        ("application", "v1.0", "valid"),
        ("notices", "v1.0", "valid"),
    }
    assert all(c["granted_at"] for c in consents)


def test_hu33_is_only_for_students(client, conn):
    assert sign_in(client, make_director(conn)["id"]).get("/api/v1/me/data").status_code == 403
    assert client.application.test_client().get("/api/v1/me/data").status_code == 401


# HU-34 -----------------------------------------------------------------------------------------


def test_hu34_corrected_data_shows_in_open_applications(app, applied):
    sign_in(app.test_client(), applied["student"]["id"]).patch(
        "/api/v1/me/data", json={"full_name": "Valentina Rojas Díaz", "semester": 6}
    )

    form = sign_in(app.test_client(), applied["director"]["id"]).get(
        f"/api/v1/applications/{applied['application_id']}"
    ).get_json()["form"]

    assert (form["full_name"], form["semester"]) == ("Valentina Rojas Díaz", 6)


def test_hu34_institutional_email_is_not_editable(client, conn):
    student = make_student(conn)

    response = sign_in(client, student["id"]).patch("/api/v1/me/data", json={"email": "otro@unal.edu.co"})

    assert response.status_code == 422
    assert response.get_json()["field"] == "email"
    assert conn.execute("SELECT email FROM app_user WHERE id = %s", (student["id"],)).fetchone()["email"] == student["email"]


# HU-35 -----------------------------------------------------------------------------------------


def test_hu35_deletion_anonymizes_the_profile_and_keeps_consents_as_legal_record(app, conn, clock, applied):
    student_id = applied["student"]["id"]

    response = sign_in(app.test_client(), student_id).delete("/api/v1/me")

    assert response.status_code == 200
    user = conn.execute("SELECT email, full_name, program, semester, deleted_at FROM app_user WHERE id = %s", (student_id,)).fetchone()
    assert user == {"email": None, "full_name": None, "program": None, "semester": None, "deleted_at": clock.now()}
    consents = conn.execute("SELECT revoked_at FROM consent WHERE user_id = %s", (student_id,)).fetchall()
    assert consents and all(c["revoked_at"] == clock.now() for c in consents)


def test_hu35_open_applications_are_withdrawn_and_the_director_sees_no_data(app, conn, applied):
    sign_in(app.test_client(), applied["student"]["id"]).delete("/api/v1/me")

    detail = sign_in(app.test_client(), applied["director"]["id"]).get(
        f"/api/v1/applications/{applied['application_id']}"
    ).get_json()

    assert detail["status"] == "withdrawn"
    assert detail["form"] is None
    answers = conn.execute("SELECT availability, motivation FROM application WHERE id = %s", (applied["application_id"],)).fetchone()
    assert answers == {"availability": None, "motivation": None}


def test_hu35_session_ends_and_emails_to_the_student_lose_their_address(app, conn, applied):
    email = {"recipient": "valentina.rojas@unal.edu.co", "template": "application_decided"}
    pending = insert_row(conn, "outbox_email", email)
    sent = insert_row(conn, "outbox_email", {**email, "status": "sent"})
    client = sign_in(app.test_client(), applied["student"]["id"])

    client.delete("/api/v1/me")

    assert client.get("/api/v1/me").status_code == 401
    rows = conn.execute("SELECT id, status, recipient FROM outbox_email WHERE id = ANY(%s)", ([pending, sent],))
    assert {row["id"]: (row["status"], row["recipient"]) for row in rows} == {
        pending: ("cancelled", None),
        sent: ("sent", None),
    }
    director = conn.execute("SELECT status FROM outbox_email WHERE template = 'new_application'").fetchone()
    assert director["status"] == "pending", "emails to other people are untouched"


def test_hu35_deletion_is_audited_without_personal_data(app, conn, applied):
    sign_in(app.test_client(), applied["student"]["id"]).delete("/api/v1/me")

    event = conn.execute("SELECT action, detail FROM audit_event WHERE action = 'profile_deleted'").fetchone()
    assert event == {"action": "profile_deleted", "detail": {"withdrawn_applications": 1}}


def test_hu35_only_students_delete_their_profile_here(client, conn):
    assert sign_in(client, make_director(conn)["id"]).delete("/api/v1/me").status_code == 403


# HU-36 -----------------------------------------------------------------------------------------


def test_hu36_revoking_notices_stops_those_emails(app, conn):
    student = make_student(conn)
    notices = insert_consent(conn, student["id"], purpose="notices")
    services = app.extensions["atlas"]
    assert services.consents.accepts_notices(student["id"]) is True

    response = sign_in(app.test_client(), student["id"]).post(f"/api/v1/me/consents/{notices}/revocation")

    assert response.status_code == 200
    assert response.get_json()["withdrawn_applications"] == 0
    assert services.consents.accepts_notices(student["id"]) is False


def test_hu36_revoking_the_application_consent_withdraws_open_applications(app, conn, applied):
    consent_id = applied["student"]["consent_id"]

    response = sign_in(app.test_client(), applied["student"]["id"]).post(f"/api/v1/me/consents/{consent_id}/revocation")

    assert response.get_json()["withdrawn_applications"] == 1
    status = conn.execute("SELECT status FROM application WHERE id = %s", (applied["application_id"],)).fetchone()
    assert status["status"] == "withdrawn"


def test_hu36_revocation_is_recorded_with_date_and_time(client, conn, clock):
    student = make_student(conn, consent=True)

    response = sign_in(client, student["id"]).post(f"/api/v1/me/consents/{student['consent_id']}/revocation")

    consent = response.get_json()["consent"]
    assert consent["status"] == "revoked"
    assert datetime.fromisoformat(consent["revoked_at"]) == clock.now()
    event = conn.execute("SELECT action, detail, occurred_at FROM audit_event").fetchone()
    assert event == {
        "action": "consent_revoked",
        "detail": {"purpose": "application", "withdrawn_applications": 0},
        "occurred_at": clock.now(),
    }


def test_hu36_cannot_revoke_twice_or_revoke_someone_elses_consent(app, conn):
    owner = make_student(conn, consent=True)
    other = make_student(conn)
    path = f"/api/v1/me/consents/{owner['consent_id']}/revocation"

    assert sign_in(app.test_client(), other["id"]).post(path).status_code == 403
    assert sign_in(app.test_client(), owner["id"]).post(path).status_code == 200
    assert sign_in(app.test_client(), owner["id"]).post(path).status_code == 409
