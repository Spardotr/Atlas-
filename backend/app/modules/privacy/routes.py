"""Consents and data rights (TH-02, HU-16, HU-33 to HU-36)."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from flask import Blueprint

from app.container import container
from app.shared.auth import Actor, login_required, sign_out_session
from app.shared.validation import json_object

bp = Blueprint("privacy", __name__)


@bp.post("/me/consents")
@login_required
def grant_consent(actor: Actor) -> tuple[dict[str, Any], int]:
    consent, created = container().consents.grant(actor, json_object())
    return consent, 201 if created else 200


@bp.post("/me/consents/<uuid:consent_id>/revocation")
@login_required
def revoke_consent(actor: Actor, consent_id: UUID) -> dict[str, Any]:
    return container().rights.revoke(actor, consent_id)


@bp.get("/me/data")
@login_required
def my_data(actor: Actor) -> dict[str, Any]:
    return container().rights.my_data(actor)


@bp.patch("/me/data")
@login_required
def correct_my_data(actor: Actor) -> dict[str, Any]:
    return container().rights.correct(actor, json_object())


@bp.delete("/me")
@login_required
def delete_me(actor: Actor) -> dict[str, Any]:
    result = container().rights.delete_profile(actor)
    sign_out_session()
    return {
        "message": "Eliminamos tus datos personales. Conservamos el registro de tus autorizaciones como soporte legal.",
        **result,
    }
