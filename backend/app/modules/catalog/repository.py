"""SQL for seedbed and research_line. Only the catalog module reads or writes these tables."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from datetime import datetime
from typing import Any
from uuid import UUID

from psycopg import Connection, sql

COLUMNS = """
    s.id, s.acronym, s.name, s.department, s.area, s.research_group, s.presentation, s.requirements,
    s.director_name, s.director_email, s.director_id, s.record_status, s.verified_at, s.updated_at,
    s.phone, s.phone_public, s.whatsapp, s.whatsapp_public, s.director_edited_fields, s.col_code, s.kind,
    s.minciencias_category
"""

# Name, description or research line contains the needle, ignoring case and accents (HU-02).
_MATCHES = """
    needle.q IS NULL
    OR strpos(lower(atlas_unaccent(s.name)), needle.q) > 0
    OR strpos(lower(atlas_unaccent(coalesce(s.presentation, ''))), needle.q) > 0
    OR EXISTS (
        SELECT 1 FROM research_line l
        WHERE l.seedbed_id = s.id AND strpos(lower(atlas_unaccent(l.name)), needle.q) > 0
    )
"""

# Optional filter: only semilleros ('seedbed') or only research groups ('research_group').
_KIND = "(%(kind)s::text IS NULL OR s.kind = %(kind)s::text)"

def search(
    conn: Connection, *, query: str | None, area: str | None, kind: str | None, limit: int, offset: int
) -> tuple[list[dict[str, Any]], int]:
    params = {"q": query, "area": area, "kind": kind, "limit": limit, "offset": offset}
    needle = "WITH needle AS (SELECT lower(atlas_unaccent(%(q)s::text)) AS q)"
    where = f"(%(area)s::text IS NULL OR s.area = %(area)s) AND ({_MATCHES}) AND {_KIND}"
    total = conn.execute(
        f"{needle} SELECT count(*) AS n FROM seedbed s, needle WHERE {where}", params
    ).fetchone()["n"]
    rows = conn.execute(
        f"""
        {needle}
        SELECT {COLUMNS}
        FROM seedbed s, needle
        WHERE {where}
        ORDER BY lower(atlas_unaccent(s.name)), s.id
        LIMIT %(limit)s OFFSET %(offset)s
        """,
        params,
    ).fetchall()
    return rows, total


def areas_in_use(conn: Connection) -> set[str]:
    return {row["area"] for row in conn.execute("SELECT DISTINCT area FROM seedbed")}


def get(conn: Connection, seedbed_id: UUID, *, for_update: bool = False) -> dict[str, Any] | None:
    lock = " FOR UPDATE" if for_update else ""
    return conn.execute(f"SELECT {COLUMNS} FROM seedbed s WHERE s.id = %s{lock}", (seedbed_id,)).fetchone()


def get_many(conn: Connection, ids: Iterable[UUID]) -> list[dict[str, Any]]:
    return conn.execute(f"SELECT {COLUMNS} FROM seedbed s WHERE s.id = ANY(%s)", (list(ids),)).fetchall()


def lines_for(conn: Connection, seedbed_ids: Iterable[UUID]) -> dict[UUID, list[str]]:
    lines: dict[UUID, list[str]] = {}
    for row in conn.execute(
        "SELECT seedbed_id, name FROM research_line WHERE seedbed_id = ANY(%s) ORDER BY created_at, name",
        (list(seedbed_ids),),
    ):
        lines.setdefault(row["seedbed_id"], []).append(row["name"])
    return lines


def replace_lines(conn: Connection, seedbed_id: UUID, names: list[str]) -> None:
    conn.execute("DELETE FROM research_line WHERE seedbed_id = %s", (seedbed_id,))
    for name in names:
        conn.execute("INSERT INTO research_line (seedbed_id, name) VALUES (%s, %s)", (seedbed_id, name))


def directed_by_email(conn: Connection, email: str) -> list[dict[str, Any]]:
    return conn.execute(
        "SELECT id, name FROM seedbed WHERE director_email = %s ORDER BY name", (email,)
    ).fetchall()


def link_director(conn: Connection, email: str, user_id: UUID) -> None:
    conn.execute(
        "UPDATE seedbed SET director_id = %s WHERE director_email = %s AND director_id IS DISTINCT FROM %s",
        (user_id, email, user_id),
    )


def update(conn: Connection, seedbed_id: UUID, values: Mapping[str, Any]) -> None:
    if not values:
        return
    assignments = sql.SQL(", ").join(
        sql.SQL("{} = {}").format(sql.Identifier(column), sql.Placeholder(column)) for column in values
    )
    conn.execute(
        sql.SQL("UPDATE seedbed SET {} WHERE id = {}").format(assignments, sql.Placeholder("id")),
        {**values, "id": seedbed_id},
    )


def verify(conn: Connection, seedbed_id: UUID, *, director_id: UUID, at: datetime) -> None:
    conn.execute(
        """
        UPDATE seedbed
        SET record_status = 'verified', verified_at = %(at)s, updated_at = %(at)s, director_id = %(director)s
        WHERE id = %(id)s
        """,
        {"at": at, "director": director_id, "id": seedbed_id},
    )


def find_for_import(conn: Connection, *, col_code: str | None, name: str) -> list[dict[str, Any]]:
    if col_code:
        return conn.execute(f"SELECT {COLUMNS} FROM seedbed s WHERE s.col_code = %s FOR UPDATE", (col_code,)).fetchall()
    return conn.execute(
        f"SELECT {COLUMNS} FROM seedbed s WHERE lower(atlas_unaccent(s.name)) = lower(atlas_unaccent(%s)) FOR UPDATE",
        (name,),
    ).fetchall()


def insert(conn: Connection, values: Mapping[str, Any]) -> UUID:
    columns = list(values)
    row = conn.execute(
        sql.SQL("INSERT INTO seedbed ({}) VALUES ({}) RETURNING id").format(
            sql.SQL(", ").join(map(sql.Identifier, columns)),
            sql.SQL(", ").join(sql.Placeholder(column) for column in columns),
        ),
        dict(values),
    ).fetchone()
    return row["id"]


# Talks and student works of a record (migration 011) -----------------------------------------------

PRODUCT_COLUMNS = (
    "p.id, p.seedbed_id, p.product_type, p.title, p.venue, p.year, p.url, p.authors, p.authors_public, "
    "p.created_at, p.updated_at"
)


def products_for(conn: Connection, seedbed_id: UUID) -> list[dict[str, Any]]:
    """Most recent first; within a year, the last one added first."""
    return conn.execute(
        f"SELECT {PRODUCT_COLUMNS} FROM product p WHERE p.seedbed_id = %s ORDER BY p.year DESC, p.created_at DESC, p.id",
        (seedbed_id,),
    ).fetchall()


def count_products(conn: Connection, seedbed_id: UUID) -> int:
    return conn.execute("SELECT count(*) AS n FROM product WHERE seedbed_id = %s", (seedbed_id,)).fetchone()["n"]


def get_product(conn: Connection, product_id: UUID, *, for_update: bool = False) -> dict[str, Any] | None:
    lock = " FOR UPDATE" if for_update else ""
    return conn.execute(f"SELECT {PRODUCT_COLUMNS} FROM product p WHERE p.id = %s{lock}", (product_id,)).fetchone()


def insert_product(conn: Connection, seedbed_id: UUID, values: Mapping[str, Any]) -> UUID:
    columns = ["seedbed_id", *values]
    row = conn.execute(
        sql.SQL("INSERT INTO product ({}) VALUES ({}) RETURNING id").format(
            sql.SQL(", ").join(map(sql.Identifier, columns)),
            sql.SQL(", ").join(sql.Placeholder(column) for column in columns),
        ),
        {**values, "seedbed_id": seedbed_id},
    ).fetchone()
    return row["id"]


def update_product(conn: Connection, product_id: UUID, values: Mapping[str, Any]) -> None:
    if not values:
        return
    assignments = sql.SQL(", ").join(
        sql.SQL("{} = {}").format(sql.Identifier(column), sql.Placeholder(column)) for column in values
    )
    conn.execute(
        sql.SQL("UPDATE product SET {} WHERE id = {}").format(assignments, sql.Placeholder("id")),
        {**values, "id": product_id},
    )


def delete_product(conn: Connection, product_id: UUID) -> None:
    conn.execute("DELETE FROM product WHERE id = %s", (product_id,))
