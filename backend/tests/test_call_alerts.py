"""Phase 11: alerts of the next opening (HU-13, HU-14)."""

from datetime import date, datetime, timedelta

import pytest

from app.modules.notifications.senders.console import ConsoleSender
from app.modules.notifications.service import OutboxDispatcher, RecipientPolicy
from app.modules.notifications.templates import TEMPLATES
from app.shared.clock import BOGOTA
from tests.factories import insert_call, insert_consent, make_director, make_student, make_vice_dean, sign_in

NOTICES = {"purpose": "notices", "notice_version": "v1.0"}
CALL = {"closes_on": "2026-12-15", "seats": 3}


@pytest.fixture
def director(conn):
    return make_director(conn, name="Robótica Móvil")


@pytest.fixture
def student(conn):
    """Declared adult, with the notices authorization."""
    student = make_student(conn, email="ana.perez@unal.edu.co")
    student["notices_id"] = insert_consent(conn, student["id"], purpose="notices")
    return student


def _ask(app, student, seedbed_id):
    return sign_in(app.test_client(), student["id"]).put(f"/api/v1/me/call-alerts/{seedbed_id}")


def _alerts(app, student):
    return sign_in(app.test_client(), student["id"]).get("/api/v1/me/call-alerts").get_json()["items"]


def _open(app, director, **changes):
    client = sign_in(app.test_client(), director["id"])
    return client.post(f"/api/v1/seedbeds/{director['seedbed_id']}/calls", json={**CALL, **changes})


def _emails(conn):
    return conn.execute(
        "SELECT recipient, purpose, payload, status FROM outbox_email WHERE template = 'call_opened' ORDER BY recipient"
    ).fetchall()


# HU-13 -----------------------------------------------------------------------------------------


def test_hu13_asking_for_the_alert_saves_it_and_it_can_be_seen(app, student, director, clock):
    response = _ask(app, student, director["seedbed_id"])

    assert response.status_code == 201
    (alert,) = _alerts(app, student)
    assert alert["seedbed"] == {"id": str(director["seedbed_id"]), "name": "Robótica Móvil"}
    assert datetime.fromisoformat(alert["created_at"]) == clock.now()


def test_hu13_nothing_is_saved_unless_the_student_asks(app, conn, student, director):
    sign_in(app.test_client(), student["id"]).get(f"/api/v1/seedbeds/{director['seedbed_id']}")

    assert _alerts(app, student) == []
    assert conn.execute("SELECT count(*) AS n FROM call_alert").fetchone()["n"] == 0


def test_hu13_the_authorization_is_separate_from_the_application_one(app, conn, director):
    student = make_student(conn, consent=True)  # only the application authorization
    path = f"/api/v1/me/call-alerts/{director['seedbed_id']}"
    client = sign_in(app.test_client(), student["id"])

    refused = client.put(path)
    assert (refused.status_code, refused.get_json()["code"]) == (409, "notices_consent_required")
    assert conn.execute("SELECT count(*) AS n FROM call_alert").fetchone()["n"] == 0

    consent = client.post("/api/v1/me/consents", json=NOTICES).get_json()
    assert client.put(path).status_code == 201
    row = conn.execute("SELECT consent_id FROM call_alert").fetchone()
    assert str(row["consent_id"]) == consent["id"]
    purposes = conn.execute("SELECT purpose FROM consent WHERE user_id = %s ORDER BY purpose", (student["id"],)).fetchall()
    assert [p["purpose"] for p in purposes] == ["application", "notices"]


def test_hu13_asking_twice_keeps_one_alert(app, conn, student, director):
    first, second = _ask(app, student, director["seedbed_id"]), _ask(app, student, director["seedbed_id"])

    assert (first.status_code, second.status_code) == (201, 200)
    assert first.get_json() == second.get_json()
    assert conn.execute("SELECT count(*) AS n FROM call_alert").fetchone()["n"] == 1


def test_hu13_without_the_adult_declaration_there_is_no_alert(app, conn, director):
    student = make_student(conn, declared=False)
    insert_consent(conn, student["id"], purpose="notices")

    response = _ask(app, student, director["seedbed_id"])

    assert (response.status_code, response.get_json()["code"]) == (409, "adult_declaration_required")


def test_hu13_with_an_open_call_the_student_applies_instead(app, conn, student, director):
    insert_call(conn, director["seedbed_id"])

    response = _ask(app, student, director["seedbed_id"])

    assert (response.status_code, response.get_json()["code"]) == (409, "call_open")


def test_hu13_a_call_that_closed_by_itself_accepts_alerts(app, conn, clock, student, director):
    insert_call(conn, director["seedbed_id"], closes_on=date(2026, 11, 19))
    clock.set(datetime(2026, 11, 19, 23, 59, tzinfo=BOGOTA))

    assert _ask(app, student, director["seedbed_id"]).status_code == 201


def test_hu13_cancelling_removes_it_and_is_idempotent(app, student, director):
    _ask(app, student, director["seedbed_id"])
    client = sign_in(app.test_client(), student["id"])
    path = f"/api/v1/me/call-alerts/{director['seedbed_id']}"

    assert [client.delete(path).status_code for _ in range(2)] == [204, 204]
    assert _alerts(app, student) == []
    assert _ask(app, student, director["seedbed_id"]).status_code == 201, "it can be asked again"


def test_hu13_alerts_belong_to_each_student(app, conn, student, director):
    other = make_student(conn)
    _ask(app, student, director["seedbed_id"])

    sign_in(app.test_client(), other["id"]).delete(f"/api/v1/me/call-alerts/{director['seedbed_id']}")

    assert _alerts(app, other) == []
    assert len(_alerts(app, student)) == 1


def test_hu13_is_only_for_students(app, conn, director):
    path = f"/api/v1/me/call-alerts/{director['seedbed_id']}"

    for user in (director, make_vice_dean(conn)):
        client = sign_in(app.test_client(), user["id"])
        assert client.get("/api/v1/me/call-alerts").status_code == 403
        assert client.put(path).status_code == 403
        assert client.delete(path).status_code == 403
    anonymous = app.test_client()
    assert [anonymous.get("/api/v1/me/call-alerts").status_code, anonymous.put(path).status_code] == [401, 401]
    assert anonymous.delete(path).status_code == 401


def test_hu13_unknown_seedbed(app, student):
    assert _ask(app, student, "00000000-0000-0000-0000-000000000000").status_code == 404


def test_hu33_my_data_includes_the_alerts(app, student, director):
    _ask(app, student, director["seedbed_id"])

    data = sign_in(app.test_client(), student["id"]).get("/api/v1/me/data").get_json()

    assert [alert["seedbed"]["name"] for alert in data["call_alerts"]] == ["Robótica Móvil"]


def test_hu36_revoking_the_notices_authorization_cancels_every_alert(app, conn, student, director):
    _ask(app, student, director["seedbed_id"])
    _ask(app, student, make_director(conn)["seedbed_id"])

    sign_in(app.test_client(), student["id"]).post(f"/api/v1/me/consents/{student['notices_id']}/revocation")

    assert _alerts(app, student) == []
    _open(app, director)
    assert _emails(conn) == []


def test_hu36_revoking_the_application_authorization_keeps_the_alerts(app, conn, student, director):
    application = insert_consent(conn, student["id"], purpose="application")
    _ask(app, student, director["seedbed_id"])

    sign_in(app.test_client(), student["id"]).post(f"/api/v1/me/consents/{application}/revocation")

    assert len(_alerts(app, student)) == 1


def test_hu35_deleting_the_profile_deletes_the_alerts(app, conn, student, director):
    _ask(app, student, director["seedbed_id"])

    assert sign_in(app.test_client(), student["id"]).delete("/api/v1/me").status_code == 200

    assert conn.execute("SELECT count(*) AS n FROM call_alert").fetchone()["n"] == 0


# HU-14 -----------------------------------------------------------------------------------------


def test_hu14_opening_the_call_queues_an_email_to_whoever_asked(app, conn, student, director):
    _ask(app, student, director["seedbed_id"])

    assert _open(app, director).status_code == 201

    (email,) = _emails(conn)
    assert (email["recipient"], email["purpose"], email["status"]) == ("ana.perez@unal.edu.co", "notices", "pending")
    assert email["payload"] == {
        "seedbed_name": "Robótica Móvil",
        "closes_on": "15/12/2026",
        "seats": 3,
        "link": f"https://atlas.test/semilleros/{director['seedbed_id']}",
        "revoke_link": "https://atlas.test/mi-cuenta?tab=autorizaciones",
    }
    assert _alerts(app, student) == [], "the alert is for one opening"


def test_hu14_the_email_leaves_on_the_workers_next_pass(app, db, clock, conn, student, director):
    _ask(app, student, director["seedbed_id"])
    _open(app, director)
    sender = ConsoleSender()
    services = app.extensions["atlas"]
    worker = OutboxDispatcher(
        db, clock, sender, TEMPLATES,
        recipients=RecipientPolicy(allow_all=True), notices_allowed=services.consents.accepts_notices_at,
    )  # fmt: skip

    worker.dispatch_pending()

    (email,) = sender.sent
    assert email.message.subject == "Robótica Móvil abrió convocatoria"


def test_hu14_whoever_did_not_ask_gets_nothing(app, conn, student, director):
    _ask(app, student, make_director(conn)["seedbed_id"])  # another seedbed
    make_student(conn)

    _open(app, director)

    assert _emails(conn) == []


def test_hu14_revoking_between_the_opening_and_the_send_stops_the_email(app, db, clock, conn, student, director):
    _ask(app, student, director["seedbed_id"])
    _open(app, director)
    sign_in(app.test_client(), student["id"]).post(f"/api/v1/me/consents/{student['notices_id']}/revocation")
    sender = ConsoleSender()

    OutboxDispatcher(
        db, clock, sender, TEMPLATES,
        recipients=RecipientPolicy(allow_all=True),
        notices_allowed=app.extensions["atlas"].consents.accepts_notices_at,
    ).dispatch_pending()  # fmt: skip

    assert not sender.sent
    assert [email["status"] for email in _emails(conn)] == ["cancelled"]


def test_hu14_closing_and_opening_again_repeats_no_email(app, conn, student, director):
    _ask(app, student, director["seedbed_id"])
    call = _open(app, director).get_json()
    sign_in(app.test_client(), director["id"]).patch(f"/api/v1/calls/{call['id']}", json={"status": "closed"})

    assert _open(app, director).status_code == 201

    assert len(_emails(conn)) == 1


def test_hu14_extending_a_call_that_closed_by_itself_is_also_an_opening(app, conn, clock, student, director):
    call = insert_call(conn, director["seedbed_id"], closes_on=date(2026, 11, 18))
    _ask(app, student, director["seedbed_id"])

    client = sign_in(app.test_client(), director["id"])
    assert client.patch(f"/api/v1/calls/{call}", json={"seats": 5}).status_code == 200
    assert _emails(conn) == [], "still closed"
    client.patch(f"/api/v1/calls/{call}", json={"closes_on": "2026-12-01"})

    (email,) = _emails(conn)
    assert email["payload"]["closes_on"] == "01/12/2026"


def test_hu14_editing_an_open_call_writes_to_nobody(app, conn, clock, student, director):
    _ask(app, student, director["seedbed_id"])
    call = _open(app, director).get_json()
    clock.set(clock.now() + timedelta(hours=1))

    sign_in(app.test_client(), director["id"]).patch(f"/api/v1/calls/{call['id']}", json={"seats": 9})

    assert len(_emails(conn)) == 1


def test_hu14_a_rejected_opening_queues_nothing_and_keeps_the_alert(app, conn, student, director):
    _ask(app, student, director["seedbed_id"])

    assert _open(app, director, seats=0).status_code == 422
    assert _open(app, make_director(conn) | {"seedbed_id": director["seedbed_id"]}).status_code == 403

    assert _emails(conn) == []
    assert len(_alerts(app, student)) == 1


def test_hu14_every_student_gets_one_email(app, conn, director):
    for index in range(3):
        student = make_student(conn, email=f"estudiante{index}@unal.edu.co")
        insert_consent(conn, student["id"], purpose="notices")
        _ask(app, student, director["seedbed_id"])

    _open(app, director)

    assert [email["recipient"] for email in _emails(conn)] == [f"estudiante{i}@unal.edu.co" for i in range(3)]
