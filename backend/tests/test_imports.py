"""Phase 1: initial load of records from CSV (TH-01)."""

import io

import pytest

from tests.factories import make_director, make_student, make_vice_dean, sign_in

HEADER = "name,area,research_group,director_email,director_name,presentation,research_lines,phone,whatsapp\n"
CSV = HEADER + (
    "Robótica Móvil,Robótica y control,GIRA,MSalcedo@unal.edu.co,Martín Salcedo,Robots autónomos,Navegación|Control,601 555 0142,300 555 0142\n"
    "Visión por Computador,Inteligencia artificial,GIVC,cortega@unal.edu.co,Camila Ortega,,Percepción 3D,,\n"
)


@pytest.fixture
def vice_dean_client(app, conn):
    return sign_in(app.test_client(), make_vice_dean(conn)["id"])


def _upload(client, text, filename="fichas.csv"):
    return client.post(
        "/api/v1/admin/seedbeds/import",
        data={"file": (io.BytesIO(text.encode("utf-8")), filename)},
        content_type="multipart/form-data",
    )


def _records(conn):
    return conn.execute(
        "SELECT name, area, research_group, director_email, phone, whatsapp, record_status, presentation "
        "FROM seedbed ORDER BY name"
    ).fetchall()


def test_th01_each_record_has_name_area_group_and_director_email(vice_dean_client, conn):
    response = _upload(vice_dean_client, CSV)

    assert response.status_code == 200
    assert response.get_json() == {"total": 2, "created": 2, "updated": 0, "unchanged": 0}
    assert [(r["name"], r["area"], r["research_group"], r["director_email"]) for r in _records(conn)] == [
        ("Robótica Móvil", "Robótica y control", "GIRA", "msalcedo@unal.edu.co"),
        ("Visión por Computador", "Inteligencia artificial", "GIVC", "cortega@unal.edu.co"),
    ]
    lines = conn.execute("SELECT name FROM research_line ORDER BY name").fetchall()
    assert [line["name"] for line in lines] == ["Control", "Navegación", "Percepción 3D"]


def test_th01_no_record_gets_phone_or_whatsapp(vice_dean_client, conn):
    _upload(vice_dean_client, CSV)

    assert {(r["phone"], r["whatsapp"]) for r in _records(conn)} == {(None, None)}


def test_th01_every_imported_record_is_preloaded(vice_dean_client, conn):
    _upload(vice_dean_client, CSV)

    assert {r["record_status"] for r in _records(conn)} == {"preloaded"}


def test_th01_a_new_load_keeps_what_the_director_edited(app, vice_dean_client, conn):
    _upload(vice_dean_client, CSV)
    seedbed = conn.execute("SELECT id FROM seedbed WHERE name = 'Robótica Móvil'").fetchone()["id"]
    director = conn.execute("INSERT INTO app_user (email, role) VALUES ('msalcedo@unal.edu.co', 'director') RETURNING id").fetchone()["id"]
    sign_in(app.test_client(), director).patch(f"/api/v1/seedbeds/{seedbed}", json={"presentation": "Texto del director"})
    sign_in(app.test_client(), director).post(f"/api/v1/seedbeds/{seedbed}/verification")

    updated = CSV.replace("GIRA", "GIRA-UN").replace("Robots autónomos", "Texto institucional")
    response = _upload(vice_dean_client, updated)

    assert response.get_json()["updated"] == 1
    record = conn.execute(
        "SELECT research_group, presentation, record_status FROM seedbed WHERE id = %s", (seedbed,)
    ).fetchone()
    assert record == {"research_group": "GIRA-UN", "presentation": "Texto del director", "record_status": "verified"}


def test_th01_an_invalid_row_saves_nothing_and_names_the_line_and_field(vice_dean_client, conn):
    bad = CSV + "Astronomía,Astrología,GAS,astro@unal.edu.co,,,Astros,,\n,Materiales,GM,,,,Metales,,\n"

    response = _upload(vice_dean_client, bad)

    assert response.status_code == 422
    body = response.get_json()
    assert body["code"] == "invalid_csv"
    assert body["field"] == "area"
    assert {(d["line"], d["field"]) for d in body["details"]} == {(4, "area"), (5, "name"), (5, "director_email")}
    assert _records(conn) == []


def test_th01_accepts_semicolon_separated_files_from_spreadsheets(vice_dean_client, conn):
    response = _upload(vice_dean_client, "﻿" + CSV.replace(",", ";"))

    assert response.status_code == 200
    assert len(_records(conn)) == 2


def test_th01_requires_the_mandatory_columns(vice_dean_client):
    response = _upload(vice_dean_client, "name,area\nX,Materiales\n")

    assert response.status_code == 422
    assert response.get_json()["field"] == "research_group"


def test_th01_only_the_vice_dean_imports(app, conn):
    for user in (make_student(conn), make_director(conn)):
        assert _upload(sign_in(app.test_client(), user["id"]), CSV).status_code == 403
    assert _upload(app.test_client(), CSV).status_code == 401
    imported = conn.execute("SELECT count(*) AS n FROM seedbed WHERE research_group IN ('GIRA', 'GIVC')").fetchone()
    assert imported["n"] == 0


def test_th01_accepts_the_areas_added_in_migration_004(vice_dean_client, conn):
    response = _upload(
        vice_dean_client,
        HEADER + "Divulgación de la astronomía,Educación y divulgación científica,OAN,cumulo@unal.edu.co,,,Astronomía,,\n",
    )

    assert response.status_code == 200
    assert [r["area"] for r in _records(conn)] == ["Educación y divulgación científica"]


def test_th01_kind_column_marks_groups_and_defaults_to_semillero(vice_dean_client, conn):
    csv = (
        "name,area,research_group,director_email,kind,research_lines\n"
        "Grupo uno,Materiales,Grupo uno,a@unal.edu.co,research_group,Línea\n"
        "Semillero uno,Materiales,Grupo uno,b@unal.edu.co,seedbed,Línea\n"
        "Semillero dos,Materiales,Grupo uno,c@unal.edu.co,,Línea\n"
    )

    assert _upload(vice_dean_client, csv).status_code == 200

    kinds = {r["name"]: r["kind"] for r in conn.execute("SELECT name, kind FROM seedbed").fetchall()}
    assert kinds == {"Grupo uno": "research_group", "Semillero uno": "seedbed", "Semillero dos": "seedbed"}


def test_th01_a_file_without_kind_does_not_change_the_kind_of_existing_records(vice_dean_client, conn):
    _upload(vice_dean_client, "name,area,research_group,director_email,kind,research_lines\nGrupo uno,Materiales,G,a@unal.edu.co,research_group,Línea\n")

    _upload(vice_dean_client, "name,area,research_group,director_email,research_lines\nGrupo uno,Materiales,G,a@unal.edu.co,Línea\n")

    assert conn.execute("SELECT kind FROM seedbed").fetchone()["kind"] == "research_group"


def test_th01_rejects_an_unknown_kind_with_line_and_field(vice_dean_client, conn):
    response = _upload(vice_dean_client, "name,area,research_group,director_email,kind,research_lines\nX,Materiales,G,a@unal.edu.co,laboratorio,Línea\n")

    assert response.status_code == 422
    body = response.get_json()
    assert body["field"] == "kind"
    assert body["details"][0]["line"] == 2
    assert conn.execute("SELECT count(*) AS n FROM seedbed").fetchone()["n"] == 0


def test_th01_minciencias_category_accepts_spanish_labels_and_stored_values(vice_dean_client, conn):
    csv = (
        "name,area,research_group,director_email,kind,minciencias_category,research_lines\n"
        "Grupo A1,Materiales,G1,a@unal.edu.co,research_group,a1,Línea\n"
        "Grupo reconocido,Materiales,G2,b@unal.edu.co,research_group,Reconocido,Línea\n"
        "Grupo sin categoría,Materiales,G3,c@unal.edu.co,research_group,No  aplica,Línea\n"
        "Grupo C,Materiales,G4,d@unal.edu.co,research_group,C,Línea\n"
        "Grupo sin dato,Materiales,G5,e@unal.edu.co,research_group,,Línea\n"
    )

    assert _upload(vice_dean_client, csv).status_code == 200

    rows = conn.execute("SELECT name, minciencias_category FROM seedbed").fetchall()
    assert {r["name"]: r["minciencias_category"] for r in rows} == {
        "Grupo A1": "A1",
        "Grupo reconocido": "recognized",
        "Grupo sin categoría": "not_applicable",
        "Grupo C": "C",
        "Grupo sin dato": None,
    }


def test_th01_a_file_without_minciencias_category_keeps_the_stored_one(vice_dean_client, conn):
    _upload(vice_dean_client, "name,area,research_group,director_email,minciencias_category,research_lines\nGrupo uno,Materiales,G,a@unal.edu.co,B,Línea\n")

    _upload(vice_dean_client, "name,area,research_group,director_email,research_lines\nGrupo uno,Materiales,G,a@unal.edu.co,Línea\n")

    assert conn.execute("SELECT minciencias_category FROM seedbed").fetchone()["minciencias_category"] == "B"


def test_th01_a_new_load_updates_the_minciencias_category(vice_dean_client, conn):
    header = "name,area,research_group,director_email,minciencias_category,research_lines\n"
    _upload(vice_dean_client, header + "Grupo uno,Materiales,G,a@unal.edu.co,C,Línea\n")

    _upload(vice_dean_client, header + "Grupo uno,Materiales,G,a@unal.edu.co,A,Línea\n")

    assert conn.execute("SELECT minciencias_category FROM seedbed").fetchone()["minciencias_category"] == "A"


def test_th01_rejects_an_unknown_minciencias_category_with_line_and_field(vice_dean_client, conn):
    response = _upload(
        vice_dean_client,
        "name,area,research_group,director_email,minciencias_category,research_lines\nX,Materiales,G,a@unal.edu.co,D,Línea\n",
    )

    assert response.status_code == 422
    body = response.get_json()
    assert body["field"] == "minciencias_category"
    assert body["details"][0]["line"] == 2
    assert conn.execute("SELECT count(*) AS n FROM seedbed").fetchone()["n"] == 0


# Every record has a research line (Vicedecanatura) -------------------------------------------------


def test_th01_requires_the_research_lines_column(vice_dean_client, conn):
    response = _upload(vice_dean_client, "name,area,research_group,director_email\nX,Materiales,G,a@unal.edu.co\n")

    assert response.status_code == 422
    assert response.get_json()["field"] == "research_lines"
    assert _records(conn) == []


@pytest.mark.parametrize("lines", ["", "|", " | "])
def test_th01_a_record_without_research_lines_saves_nothing(vice_dean_client, conn, lines):
    response = _upload(vice_dean_client, CSV + f"Sin línea,Materiales,GM,gm@unal.edu.co,,,{lines},,\n")

    assert response.status_code == 422
    body = response.get_json()
    assert body["field"] == "research_lines"
    assert body["details"] == [{"line": 4, "field": "research_lines", "message": "Falta la línea de investigación."}]
    assert _records(conn) == []
