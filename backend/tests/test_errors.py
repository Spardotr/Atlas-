import logging

import pytest

from app.shared.errors import (
    AuthenticationRequired,
    Conflict,
    NotFound,
    PermissionDenied,
    ValidationFailed,
)


def test_unknown_route_returns_json_404(client):
    response = client.get("/api/v1/does-not-exist")

    assert response.status_code == 404
    assert response.get_json() == {
        "code": "not_found",
        "message": "No encontramos el recurso solicitado.",
        "field": None,
    }


def test_wrong_method_returns_json_405_with_allowed_methods(client):
    response = client.post("/api/v1/health")

    assert response.status_code == 405
    assert response.get_json()["code"] == "method_not_allowed"
    assert "GET" in response.headers["Allow"]


@pytest.mark.parametrize(
    ("error", "status", "code"),
    [
        (AuthenticationRequired(), 401, "authentication_required"),
        (PermissionDenied(), 403, "permission_denied"),
        (NotFound(), 404, "not_found"),
        (Conflict(), 409, "conflict"),
        (ValidationFailed(), 422, "invalid_data"),
    ],
)
def test_app_errors_map_to_their_status_code(app, error, status, code):
    @app.get("/api/v1/_test/error")
    def fail():
        raise error

    response = app.test_client().get("/api/v1/_test/error")

    assert response.status_code == status
    body = response.get_json()
    assert body["code"] == code
    assert body["message"]
    assert body["field"] is None


def test_validation_errors_name_the_invalid_field(app):
    @app.post("/api/v1/_test/validation")
    def validate():
        raise ValidationFailed("El mensaje admite máximo 500 caracteres.", code="too_long", field="motivation")

    response = app.test_client().post("/api/v1/_test/validation")

    assert response.status_code == 422
    assert response.get_json() == {
        "code": "too_long",
        "message": "El mensaje admite máximo 500 caracteres.",
        "field": "motivation",
    }


def test_unexpected_errors_return_a_generic_500_and_keep_personal_data_out_of_logs(app, caplog):
    # Personal data reaches exceptions at run time (for example, in a unique-violation detail),
    # so the value comes from a variable: the logged frames show source lines, never values.
    email = "estudiante@unal.edu.co"

    @app.get("/api/v1/_test/crash")
    def crash():
        raise RuntimeError(f"duplicate key: {email}")

    with caplog.at_level(logging.ERROR):
        response = app.test_client().get("/api/v1/_test/crash")

    assert response.status_code == 500
    assert response.get_json() == {
        "code": "internal_error",
        "message": "Ocurrió un error inesperado. Intenta de nuevo más tarde.",
        "field": None,
    }
    assert email not in response.get_data(as_text=True)
    assert "RuntimeError" in caplog.text
    assert email not in caplog.text
