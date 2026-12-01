"""GET /metrics (HU-24, HU-25, HU-26)."""

from __future__ import annotations

from typing import Any

from flask import Blueprint

from app.container import container
from app.shared.auth import Actor, login_required

bp = Blueprint("metrics", __name__)


@bp.get("/metrics")
@login_required
def metrics(actor: Actor) -> dict[str, Any]:
    return container().metrics.indicators(actor)
