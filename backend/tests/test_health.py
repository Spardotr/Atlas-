from contextlib import contextmanager

import psycopg

from app import create_app
from app.shared.db import Database


class UnreachableDatabase(Database):
    @contextmanager
    def _acquire(self):
        raise psycopg.OperationalError("connection refused")
        yield  # pragma: no cover


def test_health_reports_ok_when_the_database_answers(client):
    response = client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.get_json() == {"status": "ok", "database": "ok"}


def test_health_returns_503_when_the_database_is_unreachable(config):
    app = create_app(config, database=UnreachableDatabase())

    response = app.test_client().get("/api/v1/health")

    assert response.status_code == 503
    assert response.get_json() == {
        "code": "database_unavailable",
        "message": "La base de datos no está disponible.",
        "field": None,
    }
