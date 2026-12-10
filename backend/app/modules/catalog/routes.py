"""Catalog HTTP routes. Public reads compose each record with its current call."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from flask import Blueprint, request

from app.container import container
from app.shared.auth import Actor, current_actor, login_required
from app.shared.errors import ValidationFailed
from app.shared.validation import json_object, query_page

bp = Blueprint("catalog", __name__)

MAX_QUERY_LENGTH = 100


@bp.get("/seedbeds")
def list_seedbeds() -> dict[str, Any]:
    """HU-01, HU-02, HU-03: public catalog, 20 per page in alphabetical order, optional keyword and area."""
    query = (request.args.get("q") or "").strip() or None
    if query is not None and len(query) > MAX_QUERY_LENGTH:
        raise ValidationFailed(f"La búsqueda admite máximo {MAX_QUERY_LENGTH} caracteres.", code="too_long", field="q")
    area = (request.args.get("area") or "").strip() or None
    kind = request.args.get("kind") or None
    if kind not in (None, "seedbed", "research_group"):
        raise ValidationFailed("El tipo debe ser seedbed o research_group.", code="invalid_kind", field="kind")
    result = container().catalog.search(query, query_page(), area, kind)
    _attach_calls(result["items"])
    return result


@bp.get("/areas")
def list_areas() -> dict[str, Any]:
    return {"items": container().catalog.areas()}


@bp.get("/seedbeds/<uuid:seedbed_id>")
def get_seedbed(seedbed_id: UUID) -> dict[str, Any]:
    """HU-04, HU-12: full record with its call status, closing date and seats."""
    view = container().catalog.get(seedbed_id, current_actor())
    _attach_calls([view])
    return view


@bp.post("/seedbeds/<uuid:seedbed_id>/verification")
@login_required
def verify_seedbed(actor: Actor, seedbed_id: UUID) -> dict[str, Any]:
    view = container().catalog.verify(actor, seedbed_id)
    _attach_calls([view])
    return view


@bp.patch("/seedbeds/<uuid:seedbed_id>")
@login_required
def update_seedbed(actor: Actor, seedbed_id: UUID) -> dict[str, Any]:
    view = container().catalog.update(actor, seedbed_id, json_object())
    _attach_calls([view])
    return view


def _attach_calls(items: list[dict[str, Any]]) -> None:
    services = container()
    calls = services.calls.current_calls([item["id"] for item in items])
    accepted = services.applications.accepted_counts([call["id"] for call in calls.values()])
    for item in items:
        call = calls.get(item["id"])
        if call is not None:
            call = {**call, "accepted": accepted.get(call["id"], 0)}
        item["call"] = call


# Talks and student works (migration 011) ------------------------------------------------------------


@bp.post("/seedbeds/<uuid:seedbed_id>/products")
@login_required
def add_product(actor: Actor, seedbed_id: UUID) -> tuple[dict[str, Any], int]:
    return container().catalog.add_product(actor, seedbed_id, json_object()), 201


@bp.patch("/products/<uuid:product_id>")
@login_required
def update_product(actor: Actor, product_id: UUID) -> dict[str, Any]:
    return container().catalog.update_product(actor, product_id, json_object())


@bp.delete("/products/<uuid:product_id>")
@login_required
def delete_product(actor: Actor, product_id: UUID) -> tuple[str, int]:
    container().catalog.delete_product(actor, product_id)
    return "", 204
