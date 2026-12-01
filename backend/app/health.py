"""GET /api/v1/health: liveness and database connectivity, used by the Railway healthcheck."""

from __future__ import annotations

import logging

from flask import Blueprint

from app.container import container
from app.shared.errors import ServiceUnavailable

logger = logging.getLogger(__name__)

bp = Blueprint("health", __name__)


@bp.get("/health")
def health() -> dict[str, str]:
    try:
        container().db.ping()
    except Exception as error:
        logger.warning("Health check failed: database unavailable (%s)", type(error).__name__)
        raise ServiceUnavailable(code="database_unavailable", message="La base de datos no está disponible.") from error
    return {"status": "ok", "database": "ok"}
