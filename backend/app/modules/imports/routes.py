"""POST /admin/seedbeds/import (TH-01): multipart field "file", or a text/csv body."""

from __future__ import annotations

from typing import Any

from flask import Blueprint, request

from app.container import container
from app.shared.auth import Actor, login_required
from app.shared.errors import ValidationFailed

bp = Blueprint("imports", __name__)


@bp.post("/admin/seedbeds/import")
@login_required
def import_seedbeds(actor: Actor) -> dict[str, Any]:
    upload = request.files.get("file")
    if upload is not None:
        content = upload.read()
    elif (request.mimetype or "").startswith("text/csv"):
        content = request.get_data()
    else:
        raise ValidationFailed("Adjunta el archivo CSV en el campo «file».", code="missing_file", field="file")
    return container().imports.import_csv(actor, content)
