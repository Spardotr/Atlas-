"""Fixtures: a real PostgreSQL database, recreated and migrated once per test session.

Each test runs inside a transaction that is rolled back at the end. The app under test receives a
SingleConnectionDatabase over that same connection, so the transactions it opens become savepoints
and nothing a test writes survives it.
"""

from __future__ import annotations

import os
from collections.abc import Iterator
from datetime import datetime
from uuid import uuid4

import httpx
import psycopg
import pytest
from flask import Flask
from flask.testing import FlaskClient
from psycopg import sql
from psycopg.conninfo import conninfo_to_dict, make_conninfo
from psycopg.rows import dict_row

from app import create_app
from app.config import Config
from app.shared.clock import BOGOTA, FixedClock
from app.shared.db import SingleConnectionDatabase
from migrations.migrate import apply_migrations


def with_dbname(conninfo: str, dbname: str) -> str:
    params = conninfo_to_dict(conninfo)
    params["dbname"] = dbname
    return make_conninfo(**params)


def dbname_of(conninfo: str) -> str:
    return str(conninfo_to_dict(conninfo).get("dbname", ""))


def _test_database_url() -> str:
    explicit = os.environ.get("TEST_DATABASE_URL", "").strip()
    if explicit:
        return explicit
    base = os.environ.get("DATABASE_URL", "").strip()
    if not base:
        pytest.exit("Set DATABASE_URL or TEST_DATABASE_URL to run the tests", returncode=2)
    return with_dbname(base, f"{dbname_of(base) or 'atlas'}_test")


def recreate_database(conninfo: str) -> None:
    name = dbname_of(conninfo)
    if "_test" not in name:
        raise RuntimeError(f"Refusing to recreate {name!r}: test database names must contain '_test'")
    with psycopg.connect(with_dbname(conninfo, "postgres"), autocommit=True) as admin:
        admin.execute(sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(sql.Identifier(name)))
        admin.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))


def drop_database(conninfo: str) -> None:
    name = dbname_of(conninfo)
    if "_test" not in name:
        raise RuntimeError(f"Refusing to drop {name!r}: test database names must contain '_test'")
    with psycopg.connect(with_dbname(conninfo, "postgres"), autocommit=True) as admin:
        admin.execute(sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(sql.Identifier(name)))


@pytest.fixture(autouse=True)
def no_network(monkeypatch: pytest.MonkeyPatch) -> None:
    """No test reaches the real Resend API: HTTP clients only work over httpx.MockTransport."""

    def refuse(self: httpx.HTTPTransport, request: httpx.Request) -> httpx.Response:
        raise AssertionError("tests must not use the network")

    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", refuse)


@pytest.fixture(scope="session")
def database_url() -> str:
    url = _test_database_url()
    recreate_database(url)
    apply_migrations(url)
    return url


@pytest.fixture(scope="session")
def _session_connection(database_url: str) -> Iterator[psycopg.Connection]:
    with psycopg.connect(database_url, autocommit=True, row_factory=dict_row) as conn:
        yield conn


@pytest.fixture
def conn(_session_connection: psycopg.Connection) -> Iterator[psycopg.Connection]:
    with _session_connection.transaction(force_rollback=True):
        yield _session_connection


@pytest.fixture
def db(conn: psycopg.Connection) -> SingleConnectionDatabase:
    return SingleConnectionDatabase(conn)


@pytest.fixture
def config(database_url: str) -> Config:
    return Config(
        database_url=database_url,
        secret_key="test-secret-key",
        session_cookie_secure=False,
        public_base_url="https://atlas.test",
        vice_dean_emails=frozenset({"vicedecanatura@unal.edu.co"}),
    )


# Thursday 19 November 2026, 10:00 in Bogotá: term 2026-2. Tests move it when time matters.
FIXED_NOW = datetime(2026, 11, 19, 10, 0, tzinfo=BOGOTA)


@pytest.fixture
def clock() -> FixedClock:
    return FixedClock(FIXED_NOW)


@pytest.fixture
def app(config: Config, db: SingleConnectionDatabase, clock: FixedClock) -> Flask:
    return create_app(config, database=db, clock=clock)


@pytest.fixture
def client(app: Flask) -> FlaskClient:
    return app.test_client()


@pytest.fixture
def scratch_database_url(database_url: str) -> Iterator[str]:
    """An empty database that exists only for one test (migration tests)."""
    url = with_dbname(database_url, f"{dbname_of(database_url)}_scratch_{uuid4().hex[:8]}")
    recreate_database(url)
    try:
        yield url
    finally:
        drop_database(url)
