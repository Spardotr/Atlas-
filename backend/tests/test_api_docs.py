"""API documentation: Swagger UI and the OpenAPI document, kept in sync with the real routes."""

import re
from dataclasses import replace

import pytest
import yaml
from openapi_spec_validator import validate

from app import create_app
from app.api_docs.routes import SPEC_PATH

API_PREFIX = "/api/v1"
DOCS_PATHS = {"/docs", "/openapi.yaml"}
FLASK_PARAMETER = re.compile(r"<(?:[a-z_]+:)?([a-z_]+)>")
HTTP_METHODS = {"get", "post", "put", "patch", "delete"}


@pytest.fixture
def docs_client(config, db, clock):
    return create_app(replace(config, api_docs_enabled=True), database=db, clock=clock).test_client()


def load_spec():
    return yaml.safe_load(SPEC_PATH.read_text(encoding="utf-8"))


def test_docs_are_off_unless_enabled(client):
    assert client.get("/api/v1/docs").status_code == 404
    assert client.get("/api/v1/openapi.yaml").status_code == 404


def test_docs_page_loads_pinned_swagger_ui_under_a_strict_policy(docs_client):
    response = docs_client.get("/api/v1/docs")

    assert response.status_code == 200
    assert response.mimetype == "text/html"
    html = response.get_data(as_text=True)
    assert html.count('integrity="sha384-') == 2, "Swagger UI's script and stylesheet are checked with SRI"
    policy = response.headers["Content-Security-Policy"]
    nonce = re.search(r"'nonce-([^']+)'", policy).group(1)
    assert f'<script nonce="{nonce}">' in html
    assert "connect-src 'self'" in policy, "Try it out only talks to this API"
    assert docs_client.get("/api/v1/docs").headers["Content-Security-Policy"] != policy, "a new nonce per response"


def test_docs_serve_the_openapi_document(docs_client):
    response = docs_client.get("/api/v1/openapi.yaml")

    assert response.status_code == 200
    assert response.mimetype == "application/yaml"
    assert yaml.safe_load(response.get_data(as_text=True))["info"]["title"] == "Atlas API"


def test_openapi_document_is_valid():
    validate(load_spec())


def test_openapi_documents_every_route_and_nothing_else(app):
    routes = set()
    for rule in app.url_map.iter_rules():
        if not rule.rule.startswith(API_PREFIX):
            continue
        path = FLASK_PARAMETER.sub(r"{\1}", rule.rule.removeprefix(API_PREFIX))
        if path not in DOCS_PATHS:
            routes |= {(method, path) for method in rule.methods - {"HEAD", "OPTIONS"}}
    documented = {
        (method.upper(), path)
        for path, item in load_spec()["paths"].items()
        for method in item
        if method in HTTP_METHODS
    }

    assert sorted(routes - documented) == [], "add these routes to backend/app/api_docs/openapi.yaml"
    assert sorted(documented - routes) == [], "openapi.yaml documents routes that do not exist"
