"""Talks and student works of a record (migration 011, decision of 9 December 2026)."""

import pytest
from psycopg import errors

from tests.factories import insert_row, insert_seedbed, make_director, make_student, sign_in

TALK = {
    "product_type": "talk",
    "title": "Navegación autónoma en invernaderos",
    "venue": "Encuentro Nacional de Semilleros 2026",
    "year": 2026,
    "url": "https://repositorio.unal.edu.co/handle/123",
}


def _insert_product(conn, seedbed_id, **values):
    values = {"product_type": "talk", "title": "Trabajo", "year": 2025, **values}
    return insert_row(conn, "product", {"seedbed_id": seedbed_id, **values})


def _public(app, seedbed_id):
    return app.test_client().get(f"/api/v1/seedbeds/{seedbed_id}").get_json()


# Public record ---------------------------------------------------------------------------------------


def test_products_are_public_most_recent_first(app, conn):
    seedbed = insert_seedbed(conn)
    _insert_product(conn, seedbed, title="Viejo", year=2023)
    _insert_product(conn, seedbed, title="Nuevo", year=2026, product_type="poster")
    _insert_product(conn, seedbed, title="Medio", year=2025, product_type="thesis")

    products = _public(app, seedbed)["products"]

    assert [p["title"] for p in products] == ["Nuevo", "Medio", "Viejo"]
    assert products[0]["product_type"] == "poster"


def test_a_record_without_products_returns_an_empty_list(app, conn):
    assert _public(app, insert_seedbed(conn))["products"] == []


def test_author_names_are_public_only_with_the_authors_agreement(app, conn):
    director = make_director(conn)
    _insert_product(conn, director["seedbed_id"], title="Con permiso", authors="Ana Pérez", authors_public=True)
    _insert_product(conn, director["seedbed_id"], title="Sin permiso", authors="Luis Gómez")

    public = {p["title"]: p for p in _public(app, director["seedbed_id"])["products"]}
    owner = {
        p["title"]: p
        for p in sign_in(app.test_client(), director["id"]).get(f"/api/v1/seedbeds/{director['seedbed_id']}").get_json()["products"]
    }

    assert public["Con permiso"]["authors"] == "Ana Pérez"
    assert public["Sin permiso"]["authors"] is None
    assert "authors_public" not in public["Sin permiso"]
    assert owner["Sin permiso"]["authors"] == "Luis Gómez"
    assert owner["Sin permiso"]["authors_public"] is False


# Director publishes ----------------------------------------------------------------------------------


def test_the_director_publishes_a_work_that_is_public_at_once_and_updates_the_record(app, conn, clock):
    director = make_director(conn, updated_at="2026-01-10T08:00:00-05:00")
    client = sign_in(app.test_client(), director["id"])

    response = client.post(f"/api/v1/seedbeds/{director['seedbed_id']}/products", json=TALK)

    assert response.status_code == 201
    created = response.get_json()
    assert created["title"] == TALK["title"]
    assert created["authors_public"] is False
    public = _public(app, director["seedbed_id"])
    assert [p["id"] for p in public["products"]] == [created["id"]]
    assert public["updated_at"].startswith("2026-11-19")


def test_a_research_group_also_publishes_works(app, conn):
    director = make_director(conn, kind="research_group")

    response = sign_in(app.test_client(), director["id"]).post(
        f"/api/v1/seedbeds/{director['seedbed_id']}/products", json=TALK
    )

    assert response.status_code == 201


@pytest.mark.parametrize(
    "missing, field",
    [("product_type", "product_type"), ("title", "title"), ("year", "year")],
)
def test_a_work_needs_type_title_and_year(app, conn, missing, field):
    director = make_director(conn)
    body = {**TALK, missing: "  " if missing == "title" else None}

    response = sign_in(app.test_client(), director["id"]).post(
        f"/api/v1/seedbeds/{director['seedbed_id']}/products", json=body
    )

    assert response.status_code == 422
    assert response.get_json()["field"] == field
    assert _public(app, director["seedbed_id"])["products"] == []


@pytest.mark.parametrize(
    "change, field",
    [
        ({"product_type": "patent"}, "product_type"),
        ({"url": "javascript:alert(1)"}, "url"),
        ({"url": "repositorio.unal.edu.co"}, "url"),
        ({"year": 1900}, "year"),
        ({"year": 2028}, "year"),
        ({"title": "x" * 301}, "title"),
        ({"authors_public": True}, "authors"),
        ({"email": "a@unal.edu.co"}, "email"),
    ],
)
def test_invalid_works_are_rejected_with_the_field(app, conn, change, field):
    director = make_director(conn)

    response = sign_in(app.test_client(), director["id"]).post(
        f"/api/v1/seedbeds/{director['seedbed_id']}/products", json={**TALK, **change}
    )

    assert response.status_code == 422
    assert response.get_json()["field"] == field


def test_a_record_holds_at_most_100_works(app, conn):
    director = make_director(conn)
    for i in range(100):
        _insert_product(conn, director["seedbed_id"], title=f"Trabajo {i}")

    response = sign_in(app.test_client(), director["id"]).post(
        f"/api/v1/seedbeds/{director['seedbed_id']}/products", json=TALK
    )

    assert response.status_code == 422


def test_the_director_edits_a_work(app, conn):
    director = make_director(conn)
    product = _insert_product(conn, director["seedbed_id"], title="Antes")

    response = sign_in(app.test_client(), director["id"]).patch(
        f"/api/v1/products/{product}", json={"title": "Después", "venue": "Congreso", "url": None}
    )

    assert response.status_code == 200
    public = _public(app, director["seedbed_id"])["products"][0]
    assert (public["title"], public["venue"], public["url"]) == ("Después", "Congreso", None)


def test_new_author_names_need_a_new_authorization(app, conn):
    director = make_director(conn)
    product = _insert_product(conn, director["seedbed_id"], authors="Ana Pérez", authors_public=True)
    client = sign_in(app.test_client(), director["id"])

    client.patch(f"/api/v1/products/{product}", json={"authors": "Ana Pérez y Luis Gómez"})
    assert _public(app, director["seedbed_id"])["products"][0]["authors"] is None

    client.patch(f"/api/v1/products/{product}", json={"authors_public": True})
    assert _public(app, director["seedbed_id"])["products"][0]["authors"] == "Ana Pérez y Luis Gómez"


def test_a_work_cannot_lose_its_title(app, conn):
    director = make_director(conn)
    product = _insert_product(conn, director["seedbed_id"])

    response = sign_in(app.test_client(), director["id"]).patch(f"/api/v1/products/{product}", json={"title": ""})

    assert response.status_code == 422
    assert response.get_json()["field"] == "title"


def test_the_director_deletes_a_work(app, conn):
    director = make_director(conn)
    product = _insert_product(conn, director["seedbed_id"])

    response = sign_in(app.test_client(), director["id"]).delete(f"/api/v1/products/{product}")

    assert response.status_code == 204
    assert _public(app, director["seedbed_id"])["products"] == []


# Permissions -----------------------------------------------------------------------------------------


def test_without_a_session_nobody_publishes_edits_or_deletes(app, conn):
    seedbed = insert_seedbed(conn)
    product = _insert_product(conn, seedbed)
    client = app.test_client()

    assert client.post(f"/api/v1/seedbeds/{seedbed}/products", json=TALK).status_code == 401
    assert client.patch(f"/api/v1/products/{product}", json={"title": "X"}).status_code == 401
    assert client.delete(f"/api/v1/products/{product}").status_code == 401


@pytest.mark.parametrize("who", ["student", "other_director"])
def test_only_the_director_of_the_record_manages_its_works(app, conn, who):
    owner = make_director(conn)
    product = _insert_product(conn, owner["seedbed_id"], title="Original")
    user = make_student(conn) if who == "student" else make_director(conn)
    client = sign_in(app.test_client(), user["id"])

    assert client.post(f"/api/v1/seedbeds/{owner['seedbed_id']}/products", json=TALK).status_code == 403
    assert client.patch(f"/api/v1/products/{product}", json={"title": "Cambiado"}).status_code == 403
    assert client.delete(f"/api/v1/products/{product}").status_code == 403
    assert [p["title"] for p in _public(app, owner["seedbed_id"])["products"]] == ["Original"]


def test_an_unknown_work_returns_404(app, conn):
    director = make_director(conn)
    client = sign_in(app.test_client(), director["id"])
    unknown = "00000000-0000-0000-0000-000000000000"

    assert client.patch(f"/api/v1/products/{unknown}", json={"title": "X"}).status_code == 404
    assert client.delete(f"/api/v1/products/{unknown}").status_code == 404


# Database rules --------------------------------------------------------------------------------------


def test_migration_011_rejects_unknown_types_and_unsafe_links(conn):
    seedbed = insert_seedbed(conn)

    with pytest.raises(errors.CheckViolation), conn.transaction():
        _insert_product(conn, seedbed, product_type="patent")
    with pytest.raises(errors.CheckViolation), conn.transaction():
        _insert_product(conn, seedbed, url="javascript:alert(1)")
    with pytest.raises(errors.CheckViolation), conn.transaction():
        _insert_product(conn, seedbed, authors_public=True)


def test_author_names_never_reach_the_change_log(app, conn):
    director = make_director(conn)
    client = sign_in(app.test_client(), director["id"])
    created = client.post(
        f"/api/v1/seedbeds/{director['seedbed_id']}/products",
        json={**TALK, "authors": "Ana Pérez", "authors_public": True},
    ).get_json()

    client.patch(f"/api/v1/products/{created['id']}", json={"authors": "Luis Gómez", "title": "Otro título"})

    rows = conn.execute(
        "SELECT field, old_value::text AS old, new_value::text AS new FROM change_log WHERE entity = 'product'"
    ).fetchall()
    assert {r["field"] for r in rows} >= {"title"}
    assert all(r["field"] not in ("authors", "extra") for r in rows)
    assert not any("Pérez" in (r["old"] or "") + (r["new"] or "") or "Gómez" in (r["old"] or "") + (r["new"] or "") for r in rows)
