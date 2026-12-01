"""Input parsing helpers. Each failure is a 422 that names the offending field."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from datetime import date
from typing import Any

from flask import request

from app.shared.errors import ValidationFailed


def json_object() -> dict[str, Any]:
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        raise ValidationFailed("El cuerpo de la solicitud debe ser un objeto JSON.", code="invalid_json")
    return body


def reject_unknown(payload: Mapping[str, Any], allowed: Iterable[str]) -> None:
    allowed = set(allowed)
    for key in payload:
        if key not in allowed:
            raise ValidationFailed("Este campo no se puede enviar.", code="unknown_field", field=key)


def optional_text(payload: Mapping[str, Any], field: str, *, max_length: int) -> str | None:
    """Missing, null or blank becomes None."""
    value = payload.get(field)
    if value is None:
        return None
    if not isinstance(value, str):
        raise ValidationFailed("Debe ser un texto.", code="invalid_type", field=field)
    value = value.strip()
    if len(value) > max_length:
        raise ValidationFailed(f"Admite máximo {max_length} caracteres.", code="too_long", field=field)
    return value or None


def required_text(payload: Mapping[str, Any], field: str, *, max_length: int, message: str) -> str:
    value = optional_text(payload, field, max_length=max_length)
    if value is None:
        raise ValidationFailed(message, code="required", field=field)
    return value


def required_int(payload: Mapping[str, Any], field: str, *, minimum: int, maximum: int, message: str) -> int:
    value = payload.get(field)
    if isinstance(value, str) and value.strip().isdigit():
        value = int(value.strip())
    if value is None or value == "":
        raise ValidationFailed(message, code="required", field=field)
    if isinstance(value, bool) or not isinstance(value, int) or not minimum <= value <= maximum:
        raise ValidationFailed(message, code="out_of_range", field=field)
    return value


def required_date(payload: Mapping[str, Any], field: str, *, message: str) -> date:
    value = payload.get(field)
    if not value:
        raise ValidationFailed(message, code="required", field=field)
    try:
        return date.fromisoformat(str(value))
    except ValueError:
        raise ValidationFailed("Usa el formato de fecha AAAA-MM-DD.", code="invalid_date", field=field) from None


def optional_bool(payload: Mapping[str, Any], field: str) -> bool | None:
    value = payload.get(field)
    if value is None:
        return None
    if not isinstance(value, bool):
        raise ValidationFailed("Debe ser verdadero o falso.", code="invalid_type", field=field)
    return value


def query_page(name: str = "page") -> int:
    raw = request.args.get(name, "1").strip() or "1"
    if not raw.isdigit() or not 1 <= int(raw) <= 10_000:
        raise ValidationFailed("La página debe ser un número entero positivo.", code="invalid_page", field=name)
    return int(raw)
