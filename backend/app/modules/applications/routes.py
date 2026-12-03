"""Application HTTP routes (HU-17, HU-19, HU-21, HU-23)."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from flask import Blueprint

from app.container import container
from app.shared.auth import Actor, login_required
from app.shared.validation import json_object

bp = Blueprint("applications", __name__)


@bp.post("/calls/<uuid:call_id>/applications")
@login_required
def submit_application(actor: Actor, call_id: UUID) -> tuple[dict[str, Any], int]:
    return container().applications.submit(actor, call_id, json_object()), 201


@bp.get("/me/applications")
@login_required
def my_applications(actor: Actor) -> dict[str, Any]:
    return {"items": container().applications.list_for_student(actor)}


@bp.get("/seedbeds/<uuid:seedbed_id>/applications")
@login_required
def seedbed_applications(actor: Actor, seedbed_id: UUID) -> dict[str, Any]:
    return {"items": container().applications.list_for_seedbed(actor, seedbed_id)}


@bp.get("/applications/<uuid:application_id>")
@login_required
def get_application(actor: Actor, application_id: UUID) -> dict[str, Any]:
    return container().applications.get_for_director(actor, application_id)


@bp.post("/applications/<uuid:application_id>/review")
@login_required
def review_application(actor: Actor, application_id: UUID) -> dict[str, Any]:
    return container().applications.start_review(actor, application_id)


@bp.post("/applications/<uuid:application_id>/decision")
@login_required
def decide_application(actor: Actor, application_id: UUID) -> dict[str, Any]:
    return container().applications.decide(actor, application_id, json_object())
