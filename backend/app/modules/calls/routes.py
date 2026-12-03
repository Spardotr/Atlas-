"""Call HTTP routes (HU-32) and alerts of the next opening (HU-13)."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from flask import Blueprint

from app.container import container
from app.shared.auth import Actor, login_required
from app.shared.validation import json_object

bp = Blueprint("calls", __name__)


@bp.post("/seedbeds/<uuid:seedbed_id>/calls")
@login_required
def open_call(actor: Actor, seedbed_id: UUID) -> tuple[dict[str, Any], int]:
    return container().calls.open(actor, seedbed_id, json_object()), 201


@bp.patch("/calls/<uuid:call_id>")
@login_required
def update_call(actor: Actor, call_id: UUID) -> dict[str, Any]:
    return container().calls.update(actor, call_id, json_object())


@bp.get("/me/call-alerts")
@login_required
def my_call_alerts(actor: Actor) -> dict[str, Any]:
    return {"items": container().calls.alerts_of(actor)}


@bp.put("/me/call-alerts/<uuid:seedbed_id>")
@login_required
def ask_call_alert(actor: Actor, seedbed_id: UUID) -> tuple[dict[str, Any], int]:
    alert, created = container().calls.ask_alert(actor, seedbed_id)
    return alert, 201 if created else 200


@bp.delete("/me/call-alerts/<uuid:seedbed_id>")
@login_required
def cancel_call_alert(actor: Actor, seedbed_id: UUID) -> tuple[str, int]:
    container().calls.cancel_alert(actor, seedbed_id)
    return "", 204
