"""Application errors and their JSON form: {"code", "message", "field"}.

Services raise these exceptions; the handlers registered here turn them into HTTP responses.
Codes are stable identifiers in English; messages are shown to users, in Spanish.
"""

from __future__ import annotations

import logging
from typing import Any

from flask import Flask, Response, jsonify, request
from werkzeug.exceptions import HTTPException, MethodNotAllowed

from app.shared.log import log_exception

logger = logging.getLogger(__name__)


class AppError(Exception):
    status = 500
    code = "internal_error"
    message = "Ocurrió un error inesperado. Intenta de nuevo más tarde."

    def __init__(
        self,
        message: str | None = None,
        *,
        code: str | None = None,
        field: str | None = None,
        details: list[dict[str, Any]] | None = None,
    ) -> None:
        self.message = message or type(self).message
        self.code = code or type(self).code
        self.field = field
        self.details = details  # optional list of row-level problems (CSV import)
        super().__init__(self.code)

    def to_dict(self) -> dict[str, Any]:
        body: dict[str, Any] = {"code": self.code, "message": self.message, "field": self.field}
        if self.details is not None:
            body["details"] = self.details
        return body


class AuthenticationRequired(AppError):
    status = 401
    code = "authentication_required"
    message = "Debes iniciar sesión para continuar."


class PermissionDenied(AppError):
    status = 403
    code = "permission_denied"
    message = "No tienes permiso para realizar esta acción."


class NotFound(AppError):
    status = 404
    code = "not_found"
    message = "No encontramos el recurso solicitado."


class Conflict(AppError):
    status = 409
    code = "conflict"
    message = "La operación no es posible en el estado actual del recurso."


class ValidationFailed(AppError):
    status = 422
    code = "invalid_data"
    message = "Revisa los datos enviados."


class ServiceUnavailable(AppError):
    status = 503
    code = "service_unavailable"
    message = "El servicio no está disponible en este momento. Intenta de nuevo más tarde."


_HTTP_ERRORS: dict[int, tuple[str, str]] = {
    400: ("bad_request", "La solicitud no es válida."),
    404: (NotFound.code, NotFound.message),
    405: ("method_not_allowed", "Este método no está permitido en la ruta solicitada."),
    413: ("payload_too_large", "El contenido enviado supera el tamaño máximo permitido."),
    415: ("unsupported_media_type", "El tipo de contenido enviado no es compatible."),
}


def _error_response(status: int, code: str, message: str, field: str | None = None) -> Response:
    response = jsonify({"code": code, "message": message, "field": field})
    response.status_code = status
    return response


def register_error_handlers(app: Flask) -> None:
    @app.errorhandler(AppError)
    def handle_app_error(error: AppError) -> Response:
        response = jsonify(error.to_dict())
        response.status_code = error.status
        return response

    @app.errorhandler(HTTPException)
    def handle_http_error(error: HTTPException) -> Response:
        status = error.code or 500
        code, message = _HTTP_ERRORS.get(status, ("http_error", "No pudimos procesar la solicitud."))
        response = _error_response(status, code, message)
        if isinstance(error, MethodNotAllowed) and error.valid_methods:
            response.headers["Allow"] = ", ".join(sorted(error.valid_methods))
        return response

    @app.errorhandler(Exception)
    def handle_unexpected_error(error: Exception) -> Response:
        log_exception(logger, f"Unhandled error on {request.method} {request.path}", error)
        return _error_response(AppError.status, AppError.code, AppError.message)
