"""SQL over the analytics schema. Aggregates only: no row identifies a person."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from psycopg import Connection


def applications_per_term(conn: Connection, terms: list[str]) -> dict[str, int]:
    rows = conn.execute(
        "SELECT term, count(*) AS n FROM analytics.application_fact WHERE term = ANY(%s) GROUP BY term",
        (terms,),
    ).fetchall()
    return {row["term"]: row["n"] for row in rows}


def record_status(conn: Connection, *, stale_before: datetime) -> dict[str, Any]:
    return conn.execute(
        """
        SELECT count(*) AS total,
               count(*) FILTER (WHERE record_status = 'verified') AS verified,
               count(*) FILTER (WHERE updated_at < %s) AS stale
        FROM analytics.seedbed_record
        """,
        (stale_before,),
    ).fetchone()


def authorization_coverage(conn: Connection, term: str) -> dict[str, Any]:
    return conn.execute(
        """
        SELECT count(*) AS total,
               count(*) FILTER (WHERE authorized_at_submission) AS authorized
        FROM analytics.application_fact
        WHERE term = %s
        """,
        (term,),
    ).fetchone()
