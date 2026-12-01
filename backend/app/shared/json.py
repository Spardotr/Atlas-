"""JSON encoding: ISO 8601 dates and string UUIDs (Flask's default uses RFC 822 dates)."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any
from uuid import UUID

from flask.json.provider import DefaultJSONProvider


class AtlasJSONProvider(DefaultJSONProvider):
    ensure_ascii = False
    sort_keys = False

    @staticmethod
    def default(o: Any) -> Any:
        if isinstance(o, datetime):
            return o.isoformat()
        if isinstance(o, date):
            return o.isoformat()
        if isinstance(o, UUID):
            return str(o)
        return DefaultJSONProvider.default(o)
