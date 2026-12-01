"""GET /docs (Swagger UI) and GET /openapi.yaml, only when API_DOCS_ENABLED is on.

The page is served from the API's own origin, so "Try it out" sends the session cookie like the app
does: sign in with POST /auth/dev-login (or in the app) and every request runs as that user.
Swagger UI comes from a CDN pinned to one version and checked with Subresource Integrity.
"""

from __future__ import annotations

import secrets
from pathlib import Path

from flask import Blueprint, Response

from app.container import container
from app.shared.errors import NotFound

bp = Blueprint("api_docs", __name__)

SPEC_PATH = Path(__file__).with_name("openapi.yaml")
SPEC_URL = "/api/v1/openapi.yaml"

SWAGGER_UI = "https://cdn.jsdelivr.net/npm/swagger-ui-dist@5.36.0"
SWAGGER_UI_JS_SRI = "sha384-fUpRgC19yPykTqzdrUbdAg8NTiu16NEKf9U12J+IJWCg8/1mEI8f2+PEIz60Wyd+"
SWAGGER_UI_CSS_SRI = "sha384-z/AtSaOHGn5MJ5auAHXUypohywlIWLBZo1jeGmhdpVIbCnFhxAH92cwdV41oyINc"

PAGE = """<!doctype html>
<html lang="es">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Atlas API · Swagger</title>
  <link rel="stylesheet" href="{cdn}/swagger-ui.css" integrity="{css_sri}" crossorigin="anonymous">
</head>
<body>
  <div id="swagger-ui"></div>
  <script src="{cdn}/swagger-ui-bundle.js" integrity="{js_sri}" crossorigin="anonymous"></script>
  <script nonce="{nonce}">
    window.ui = SwaggerUIBundle({{
      url: "{spec_url}",
      dom_id: "#swagger-ui",
      deepLinking: true,
      tryItOutEnabled: true,
      displayRequestDuration: true,
      defaultModelsExpandDepth: 0
    }});
  </script>
</body>
</html>
"""

CONTENT_SECURITY_POLICY = (
    "default-src 'none'; "
    "script-src 'nonce-{nonce}' https://cdn.jsdelivr.net; "
    "style-src 'unsafe-inline' https://cdn.jsdelivr.net; "
    "img-src 'self' data: blob: https://cdn.jsdelivr.net; "
    "font-src data: https://cdn.jsdelivr.net; "
    "connect-src 'self'; "
    "base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
)


def _require_enabled() -> None:
    if not container().config.api_docs_enabled:
        raise NotFound()


@bp.get("/openapi.yaml")
def openapi_document() -> Response:
    _require_enabled()
    response = Response(SPEC_PATH.read_bytes(), content_type="application/yaml; charset=utf-8")
    response.headers["Cache-Control"] = "no-store"
    return response


@bp.get("/docs")
def swagger_ui() -> Response:
    _require_enabled()
    nonce = secrets.token_urlsafe(16)
    page = PAGE.format(
        cdn=SWAGGER_UI, css_sri=SWAGGER_UI_CSS_SRI, js_sri=SWAGGER_UI_JS_SRI, nonce=nonce, spec_url=SPEC_URL
    )
    response = Response(page, content_type="text/html; charset=utf-8")
    response.headers["Content-Security-Policy"] = CONTENT_SECURITY_POLICY.format(nonce=nonce)
    response.headers["Cache-Control"] = "no-store"
    return response
