"""Transaction semantics that the services rely on (app/shared/db.py)."""

import pytest

from tests.factories import insert_seedbed


def _seedbed_names(conn):
    return [row["name"] for row in conn.execute("SELECT name FROM seedbed ORDER BY name")]


def test_nested_transactions_share_the_outer_connection(db):
    with db.transaction() as outer, db.transaction() as inner:
        assert inner is outer


def test_a_failure_inside_the_outer_transaction_rolls_back_the_inner_work(db, conn):
    with pytest.raises(RuntimeError), db.transaction():
        with db.transaction() as inner:
            insert_seedbed(inner, name="Semillero interno")
        raise RuntimeError("the outer operation fails after the inner one finished")

    assert "Semillero interno" not in _seedbed_names(conn)


def test_a_committed_transaction_keeps_its_work(db, conn):
    with db.transaction() as tx:
        insert_seedbed(tx, name="Semillero confirmado")

    assert "Semillero confirmado" in _seedbed_names(conn)
