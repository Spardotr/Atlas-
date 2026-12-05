"""Phase 3: calls (HU-32, HU-12)."""

from datetime import date, datetime

from app.shared.clock import BOGOTA
from tests.factories import VALID_FORM, insert_call, make_director, make_student, sign_in


def _call_of(client, seedbed_id):
    return client.get(f"/api/v1/seedbeds/{seedbed_id}").get_json()["call"]


# HU-32 -----------------------------------------------------------------------------------------


def test_hu32_director_opens_a_call_and_students_can_apply(app, conn):
    director = make_director(conn)
    student = make_student(conn, consent=True)

    opened = sign_in(app.test_client(), director["id"]).post(
        f"/api/v1/seedbeds/{director['seedbed_id']}/calls", json={"closes_on": "2026-12-04", "seats": 4}
    )
    assert opened.status_code == 201
    call = opened.get_json()
    assert (call["status"], call["seats"], call["closes_on"], call["term"]) == ("open", 4, "2026-12-04", "2026-2")

    applied = sign_in(app.test_client(), student["id"]).post(f"/api/v1/calls/{call['id']}/applications", json=VALID_FORM)
    assert applied.status_code == 201


def test_hu32_call_closes_by_itself_at_2359_bogota(client, conn, clock):
    director = make_director(conn)
    insert_call(conn, director["seedbed_id"], closes_on=date(2026, 11, 20))

    clock.set(datetime(2026, 11, 20, 23, 58, tzinfo=BOGOTA))
    assert _call_of(client, director["seedbed_id"])["status"] == "open"

    clock.set(datetime(2026, 11, 20, 23, 59, tzinfo=BOGOTA))
    assert _call_of(client, director["seedbed_id"])["status"] == "closed"


def test_hu32_director_can_close_the_call_early(app, conn, clock):
    director = make_director(conn)
    call = insert_call(conn, director["seedbed_id"], seats=1)

    response = sign_in(app.test_client(), director["id"]).patch(f"/api/v1/calls/{call}", json={"status": "closed"})

    assert response.status_code == 200
    assert response.get_json()["status"] == "closed"
    assert datetime.fromisoformat(response.get_json()["closed_at"]) == clock.now()
    assert _call_of(app.test_client(), director["seedbed_id"])["status"] == "closed"


def test_hu32_director_assigns_new_closing_date_and_seats(client, conn):
    director = make_director(conn)
    call = insert_call(conn, director["seedbed_id"], seats=3)

    response = sign_in(client, director["id"]).patch(f"/api/v1/calls/{call}", json={"closes_on": "2026-12-10", "seats": 6})

    assert response.status_code == 200
    assert (response.get_json()["closes_on"], response.get_json()["seats"]) == ("2026-12-10", 6)


def test_hu32_a_seedbed_has_one_open_call_at_a_time(client, conn):
    director = make_director(conn)
    insert_call(conn, director["seedbed_id"])

    response = sign_in(client, director["id"]).post(
        f"/api/v1/seedbeds/{director['seedbed_id']}/calls", json={"closes_on": "2026-12-20", "seats": 2}
    )

    assert response.status_code == 409
    assert response.get_json()["code"] == "call_already_open"


def test_hu32_an_expired_call_does_not_block_a_new_one(client, conn):
    director = make_director(conn)
    expired = insert_call(conn, director["seedbed_id"], closes_on=date(2026, 11, 1))

    response = sign_in(client, director["id"]).post(
        f"/api/v1/seedbeds/{director['seedbed_id']}/calls", json={"closes_on": "2026-12-20", "seats": 2}
    )

    assert response.status_code == 201
    old = conn.execute("SELECT status, closed_at FROM open_call WHERE id = %s", (expired,)).fetchone()
    assert old["status"] == "closed"
    assert old["closed_at"] == datetime(2026, 11, 1, 23, 59, tzinfo=BOGOTA)


def test_hu32_closing_date_cannot_be_in_the_past(client, conn):
    director = make_director(conn)

    response = sign_in(client, director["id"]).post(
        f"/api/v1/seedbeds/{director['seedbed_id']}/calls", json={"closes_on": "2026-11-18", "seats": 2}
    )

    assert response.status_code == 422
    assert response.get_json()["field"] == "closes_on"


def test_hu32_only_the_seedbeds_director_manages_its_calls(app, conn):
    owner = make_director(conn)
    other = make_director(conn)
    student = make_student(conn)
    call = insert_call(conn, owner["seedbed_id"])
    open_path = f"/api/v1/seedbeds/{owner['seedbed_id']}/calls"
    body = {"closes_on": "2026-12-20", "seats": 2}

    for user in (other, student):
        client = sign_in(app.test_client(), user["id"])
        assert client.post(open_path, json=body).status_code == 403
        assert client.patch(f"/api/v1/calls/{call}", json={"status": "closed"}).status_code == 403
    assert app.test_client().patch(f"/api/v1/calls/{call}", json={"status": "closed"}).status_code == 401
    assert _call_of(app.test_client(), owner["seedbed_id"])["status"] == "open"


# HU-12 -----------------------------------------------------------------------------------------


def test_hu12_open_call_shows_closing_date_and_seats(client, conn):
    director = make_director(conn)
    insert_call(conn, director["seedbed_id"], closes_on=date(2026, 12, 4), seats=5)

    call = _call_of(client, director["seedbed_id"])

    assert call["status"] == "open"
    assert call["closes_on"] == "2026-12-04"
    assert call["seats"] == 5
    assert call["accepted"] == 0


def test_hu12_closed_call_does_not_accept_applications(client, conn):
    director = make_director(conn)
    call = insert_call(conn, director["seedbed_id"], status="closed", closed_at="2026-11-10T10:00:00-05:00")
    student = make_student(conn, consent=True)

    response = sign_in(client, student["id"]).post(f"/api/v1/calls/{call}/applications", json=VALID_FORM)

    assert response.status_code == 409
    assert response.get_json()["message"] == "Este semillero no tiene convocatoria abierta."
    assert conn.execute("SELECT count(*) AS n FROM application").fetchone()["n"] == 0


def test_kind_a_research_group_cannot_open_a_call(app, conn):
    director = make_director(conn, kind="research_group")

    response = sign_in(app.test_client(), director["id"]).post(
        f"/api/v1/seedbeds/{director['seedbed_id']}/calls", json={"closes_on": "2026-12-04", "seats": 4}
    )

    assert response.status_code == 409
    assert response.get_json()["code"] == "research_group_has_no_calls"
