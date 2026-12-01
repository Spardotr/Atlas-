"""audit_event: decisions, revocations and deletions. Insert-only; details never carry names or emails."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime
from typing import Any
from uuid import UUID

from psycopg import Connection
from psycopg.types.json import Jsonb


def record(
    conn: Connection,
    *,
    actor_id: UUID | None,
    action: str,
    entity: str,
    entity_id: UUID | None,
    occurred_at: datetime,
    detail: Mapping[str, Any] | None = None,
) -> None:
    conn.execute(
        """
        INSERT INTO audit_event (actor_id, action, entity, entity_id, detail, occurred_at)
        VALUES (%s, %s, %s, %s, %s, %s)
        """,
        (actor_id, action, entity, entity_id, Jsonb(dict(detail or {})), occurred_at),
    )
