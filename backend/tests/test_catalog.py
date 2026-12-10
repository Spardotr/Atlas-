"""Phase 1 and 3: catalog (HU-01, HU-02, HU-04) and the director's record (HU-29, HU-30)."""

import time
import unicodedata
from datetime import date, datetime

import pytest

from tests.factories import (
    insert_call,
    insert_line,
    insert_seedbed,
    make_director,
    make_student,
    sign_in,
)


def _plain(text):
    return "".join(c for c in unicodedata.normalize("NFD", text.lower()) if not unicodedata.combining(c))


def _ids(response):
    return {item["id"] for item in response.get_json()["items"]}


# HU-01 -----------------------------------------------------------------------------------------


def test_hu01_lists_every_seedbed_without_a_session(client, conn):
    created = {str(insert_seedbed(conn, name=f"Semillero {i:02d}")) for i in range(25)}

    first = client.get("/api/v1/seedbeds")
    second = client.get("/api/v1/seedbeds?page=2")

    assert first.status_code == 200
    assert first.get_json()["total"] == 25
    assert _ids(first) | _ids(second) == created


def test_hu01_pages_hold_20_seedbeds_in_alphabetical_order(client, conn):
    names = [f"Semillero {i:02d}" for i in range(20, 0, -1)] + ["Ánodos y baterías", "biomecánica", "Óptica"]
    for name in names:
        insert_seedbed(conn, name=name)

    first = client.get("/api/v1/seedbeds").get_json()
    second = client.get("/api/v1/seedbeds?page=2").get_json()

    assert first["page_size"] == 20
    assert len(first["items"]) == 20
    listed = [item["name"] for item in first["items"] + second["items"]]
    assert listed == sorted(names, key=_plain)


def test_hu01_cards_bring_name_area_and_call_status(client, conn):
    with_call = insert_seedbed(conn, name="A con convocatoria", area="Ciencia de datos")
    insert_call(conn, with_call)
    insert_seedbed(conn, name="B sin convocatoria")

    items = client.get("/api/v1/seedbeds").get_json()["items"]

    assert items[0]["name"] == "A con convocatoria"
    assert items[0]["area"] == "Ciencia de datos"
    assert items[0]["call"]["status"] == "open"
    assert items[1]["call"] is None


def test_hu01_rejects_an_invalid_page(client):
    response = client.get("/api/v1/seedbeds?page=cero")

    assert response.status_code == 422
    assert response.get_json()["field"] == "page"


def test_hu01_hu02_answer_within_600_ms_at_p95(client, conn):
    for i in range(300):
        seedbed = insert_seedbed(conn, name=f"Semillero {i:03d}", presentation="Investigación aplicada en ingeniería")
        insert_line(conn, seedbed, f"Línea {i}")
        if i % 3 == 0:
            insert_call(conn, seedbed)

    durations = []
    for path in ["/api/v1/seedbeds", "/api/v1/seedbeds?page=7", "/api/v1/seedbeds?q=ingenieria", "/api/v1/seedbeds?q=línea 2"] * 5:
        start = time.perf_counter()
        assert client.get(path).status_code == 200
        durations.append(time.perf_counter() - start)

    p95 = sorted(durations)[int(len(durations) * 0.95) - 1]
    assert p95 < 0.6


# HU-02 -----------------------------------------------------------------------------------------


def test_hu02_finds_the_keyword_in_name_description_or_line(client, conn):
    by_name = insert_seedbed(conn, name="Robótica Móvil")
    by_description = insert_seedbed(conn, name="Control", presentation="Proyectos de robótica educativa")
    by_line = insert_seedbed(conn, name="Visión")
    insert_line(conn, by_line, "Percepción para robótica")
    insert_seedbed(conn, name="Materiales", presentation="Compuestos con fibras naturales")

    response = client.get("/api/v1/seedbeds?q=robótica")

    assert _ids(response) == {str(by_name), str(by_description), str(by_line)}


@pytest.mark.parametrize("query", ["ROBOTICA", "robotica", "RóBóTiCa", "robótica"])
def test_hu02_ignores_case_and_accents(client, conn, query):
    expected = insert_seedbed(conn, name="Robótica Móvil")
    insert_seedbed(conn, name="Energía Solar")

    assert _ids(client.get(f"/api/v1/seedbeds?q={query}")) == {str(expected)}


def test_hu02_search_works_the_same_with_and_without_a_session(app, conn):
    insert_seedbed(conn, name="Robótica Móvil")
    insert_seedbed(conn, name="Energía Solar")
    student = make_student(conn)

    anonymous = app.test_client().get("/api/v1/seedbeds?q=robotica").get_json()
    with_session = sign_in(app.test_client(), student["id"]).get("/api/v1/seedbeds?q=robotica").get_json()

    assert anonymous == with_session
    assert anonymous["total"] == 1


# HU-04 -----------------------------------------------------------------------------------------


def test_hu04_record_shows_the_seven_fields(client, conn):
    seedbed = insert_seedbed(
        conn,
        name="Robótica Móvil",
        presentation="Robots móviles autónomos.",
        requirements="Python y C++.",
        director_name="Martín Salcedo",
        director_email="msalcedo@unal.edu.co",
    )
    insert_line(conn, seedbed, "Navegación autónoma")
    insert_call(conn, seedbed, closes_on=date(2026, 12, 4), seats=5)

    record = client.get(f"/api/v1/seedbeds/{seedbed}").get_json()

    assert record["name"] == "Robótica Móvil"
    assert record["presentation"] == "Robots móviles autónomos."
    assert record["research_lines"] == ["Navegación autónoma"]
    assert record["director"] == {"name": "Martín Salcedo", "email": "msalcedo@unal.edu.co"}
    assert record["requirements"] == "Python y C++."
    assert record["call"]["status"] == "open"


def test_hu04_empty_fields_come_back_empty_for_sin_informacion(client, conn):
    seedbed = insert_seedbed(conn, presentation="   ", requirements=None, director_name="")

    record = client.get(f"/api/v1/seedbeds/{seedbed}").get_json()

    assert record["presentation"] is None
    assert record["requirements"] is None
    assert record["director"]["name"] is None
    assert record["research_lines"] == []
    assert record["call"] is None


def test_hu04_shows_record_status_and_update_date(client, conn):
    preloaded = insert_seedbed(conn, updated_at="2026-05-02T08:00:00-05:00")
    verified = insert_seedbed(conn, record_status="verified", verified_at="2026-10-01T08:00:00-05:00")

    first = client.get(f"/api/v1/seedbeds/{preloaded}").get_json()
    second = client.get(f"/api/v1/seedbeds/{verified}").get_json()

    assert first["record_status"] == "preloaded"
    assert first["updated_at"].startswith("2026-05-02")
    assert second["record_status"] == "verified"


def test_hu04_never_returns_a_phone_the_director_did_not_authorize(client, conn):
    seedbed = insert_seedbed(conn, phone="601 555 0142", phone_public=False, whatsapp="300 555 0142", whatsapp_public=True)

    record = client.get(f"/api/v1/seedbeds/{seedbed}").get_json()

    assert record["contact"] == {"phone": None, "whatsapp": "300 555 0142"}
    assert "601 555 0142" not in str(record)


def test_hu04_unknown_seedbed_returns_404(client):
    response = client.get("/api/v1/seedbeds/00000000-0000-0000-0000-000000000000")

    assert response.status_code == 404


# HU-29 -----------------------------------------------------------------------------------------


def test_hu29_matching_director_verifies_the_preloaded_record(client, conn, clock):
    director = make_director(conn)

    response = sign_in(client, director["id"]).post(f"/api/v1/seedbeds/{director['seedbed_id']}/verification")

    assert response.status_code == 200
    record = response.get_json()
    assert record["record_status"] == "verified"
    assert datetime.fromisoformat(record["verified_at"]) == clock.now()


def test_hu29_other_email_gets_instructions_to_request_a_correction(client, conn):
    director = make_director(conn)
    student = make_student(conn)

    response = sign_in(client, student["id"]).post(f"/api/v1/seedbeds/{director['seedbed_id']}/verification")

    assert response.status_code == 403
    body = response.get_json()
    assert body["code"] == "not_record_director"
    assert "Vicedecanatura" in body["message"]
    status = conn.execute("SELECT record_status FROM seedbed WHERE id = %s", (director["seedbed_id"],)).fetchone()
    assert status["record_status"] == "preloaded"


def test_hu29_requires_a_session(client, conn):
    director = make_director(conn)

    assert client.post(f"/api/v1/seedbeds/{director['seedbed_id']}/verification").status_code == 401


# HU-30 -----------------------------------------------------------------------------------------


def test_hu30_saved_changes_are_public_at_once_and_update_the_date(app, conn, clock):
    director = make_director(conn, presentation="Antes", updated_at="2026-01-10T08:00:00-05:00")
    client = sign_in(app.test_client(), director["id"])

    response = client.patch(
        f"/api/v1/seedbeds/{director['seedbed_id']}",
        json={"presentation": "Después", "requirements": "Python", "research_lines": ["Visión", "Control"]},
    )

    assert response.status_code == 200
    public = app.test_client().get(f"/api/v1/seedbeds/{director['seedbed_id']}").get_json()
    assert public["presentation"] == "Después"
    assert public["requirements"] == "Python"
    assert sorted(public["research_lines"]) == ["Control", "Visión"]
    assert datetime.fromisoformat(public["updated_at"]) == clock.now()


def test_hu30_new_phone_is_published_only_with_authorization(app, conn):
    director = make_director(conn)
    client = sign_in(app.test_client(), director["id"])
    path = f"/api/v1/seedbeds/{director['seedbed_id']}"

    client.patch(path, json={"phone": "601 555 0100"})
    assert app.test_client().get(path).get_json()["contact"]["phone"] is None

    client.patch(path, json={"phone_public": True})
    assert app.test_client().get(path).get_json()["contact"]["phone"] == "601 555 0100"

    client.patch(path, json={"phone": "601 555 0199"})
    assert app.test_client().get(path).get_json()["contact"]["phone"] is None, "a new number needs a new authorization"

    client.patch(path, json={"whatsapp": "300 555 0100", "whatsapp_public": True})
    assert app.test_client().get(path).get_json()["contact"]["whatsapp"] == "300 555 0100"


def test_hu30_cannot_authorize_publishing_an_empty_phone(client, conn):
    director = make_director(conn)

    response = sign_in(client, director["id"]).patch(f"/api/v1/seedbeds/{director['seedbed_id']}", json={"phone_public": True})

    assert response.status_code == 422
    assert response.get_json()["field"] == "phone"


def test_hu30_director_cannot_edit_other_records(app, conn):
    owner = make_director(conn, presentation="Original")
    other = make_director(conn)
    student = make_student(conn)
    path = f"/api/v1/seedbeds/{owner['seedbed_id']}"

    assert sign_in(app.test_client(), other["id"]).patch(path, json={"presentation": "X"}).status_code == 403
    assert sign_in(app.test_client(), student["id"]).patch(path, json={"presentation": "X"}).status_code == 403
    assert app.test_client().patch(path, json={"presentation": "X"}).status_code == 401
    assert app.test_client().get(path).get_json()["presentation"] == "Original"


def test_hu30_director_cannot_change_institutional_fields(client, conn):
    director = make_director(conn)

    response = sign_in(client, director["id"]).patch(f"/api/v1/seedbeds/{director['seedbed_id']}", json={"name": "Otro"})

    assert response.status_code == 422
    assert response.get_json()["field"] == "name"


def test_hu30_owner_sees_unpublished_contact_settings(app, conn):
    director = make_director(conn, phone="601 555 0100", phone_public=False)
    path = f"/api/v1/seedbeds/{director['seedbed_id']}"

    owner_view = sign_in(app.test_client(), director["id"]).get(path).get_json()
    public_view = app.test_client().get(path).get_json()

    assert owner_view["contact_settings"]["phone"] == "601 555 0100"
    assert "contact_settings" not in public_view


# HU-03 -----------------------------------------------------------------------------------------


def test_hu03_areas_are_those_with_at_least_one_seedbed_in_list_order(client, conn):
    insert_seedbed(conn, area="Materiales")
    insert_seedbed(conn, area="Bioingeniería")
    insert_seedbed(conn, area="Bioingeniería")

    assert client.get("/api/v1/areas").get_json() == {"items": ["Bioingeniería", "Materiales"]}


def test_hu03_area_links_never_lead_to_an_empty_search(client, conn):
    insert_seedbed(conn, area="Electrónica")
    insert_seedbed(conn, area="Materiales")

    for area in client.get("/api/v1/areas").get_json()["items"]:
        assert client.get("/api/v1/seedbeds", query_string={"area": area}).get_json()["total"] > 0


def test_hu03_area_filters_the_catalog_and_combines_with_the_keyword(client, conn):
    insert_seedbed(conn, name="Robots blandos", area="Materiales")
    insert_seedbed(conn, name="Robots móviles", area="Robótica y control")
    insert_seedbed(conn, name="Aleaciones", area="Materiales")

    def names(**query):
        return [item["name"] for item in client.get("/api/v1/seedbeds", query_string=query).get_json()["items"]]

    assert names(area="Materiales") == ["Aleaciones", "Robots blandos"]
    assert names(area="Materiales", q="ROBOTS") == ["Robots blandos"]


def test_hu03_an_unknown_area_is_invalid(client):
    response = client.get("/api/v1/seedbeds", query_string={"area": "Gastronomía"})

    assert response.status_code == 422
    assert response.get_json()["field"] == "area"


def test_hu03_a_search_without_matches_is_empty_and_not_an_error(client, conn):
    insert_seedbed(conn)

    response = client.get("/api/v1/seedbeds", query_string={"q": "<xyz>"})

    assert (response.status_code, response.get_json()["total"]) == (200, 0)

# Separation of semilleros and research groups (migration 009) ---------------------------------------


def test_kind_a_record_is_a_seedbed_by_default_and_the_view_says_so(client, conn):
    seedbed = insert_seedbed(conn)

    item = client.get(f"/api/v1/seedbeds/{seedbed}").get_json()

    assert item["kind"] == "seedbed"


def test_kind_filter_lists_only_semilleros_or_only_groups(client, conn):
    seedbed = insert_seedbed(conn, name="Semillero de robótica")
    group = insert_seedbed(conn, name="Grupo de robótica", kind="research_group")

    everything = client.get("/api/v1/seedbeds")
    only_seedbeds = client.get("/api/v1/seedbeds?kind=seedbed")
    only_groups = client.get("/api/v1/seedbeds?kind=research_group")

    assert _ids(everything) == {str(seedbed), str(group)}
    assert _ids(only_seedbeds) == {str(seedbed)}
    assert _ids(only_groups) == {str(group)}
    assert only_groups.get_json()["total"] == 1


def test_kind_filter_combines_with_the_keyword_search(client, conn):
    insert_seedbed(conn, name="Robótica semillero")
    group = insert_seedbed(conn, name="Robótica grupo", kind="research_group")

    response = client.get("/api/v1/seedbeds?q=robotica&kind=research_group")

    assert _ids(response) == {str(group)}


def test_kind_filter_rejects_an_unknown_kind(client):
    response = client.get("/api/v1/seedbeds?kind=laboratorio")

    assert response.status_code == 422
    assert response.get_json()["field"] == "kind"


# Minciencias category of research groups (migration 010) ---------------------------------------------


def test_minciencias_category_is_in_the_record_and_the_catalog(client, conn):
    group = insert_seedbed(conn, kind="research_group", minciencias_category="A1")
    not_applicable = insert_seedbed(conn, kind="research_group", minciencias_category="not_applicable")
    unknown = insert_seedbed(conn, kind="research_group")

    record = client.get(f"/api/v1/seedbeds/{group}").get_json()
    items = {i["id"]: i for i in client.get("/api/v1/seedbeds?kind=research_group").get_json()["items"]}

    assert record["minciencias_category"] == "A1"
    assert items[str(not_applicable)]["minciencias_category"] == "not_applicable"
    assert items[str(unknown)]["minciencias_category"] is None


@pytest.mark.parametrize("lines", [[], ["", "   "]])
def test_hu30_director_cannot_leave_the_record_without_research_lines(app, conn, lines):
    director = make_director(conn)
    insert_line(conn, director["seedbed_id"], "Robótica móvil")
    client = sign_in(app.test_client(), director["id"])
    path = f"/api/v1/seedbeds/{director['seedbed_id']}"

    response = client.patch(path, json={"research_lines": lines})

    assert response.status_code == 422
    assert response.get_json()["field"] == "research_lines"
    assert app.test_client().get(path).get_json()["research_lines"] == ["Robótica móvil"]
