"""Database access: a psycopg connection pool plus one ambient connection per execution context.

Services open their work with ``db.transaction()``. When a service calls another module's service
inside that block, the inner ``db.transaction()`` reuses the same connection as a savepoint, so the
whole operation commits or rolls back together while each module keeps querying only its own tables.
Statements outside ``transaction()`` run in autocommit mode.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Iterator
from contextlib import AbstractContextManager, contextmanager
from contextvars import ContextVar

from psycopg import Connection
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

# (database, connection) checked out in the current thread or context, if any.
_ambient: ContextVar[tuple[Database, Connection] | None] = ContextVar("atlas_db_ambient", default=None)


class Database(ABC):
    @abstractmethod
    def _acquire(self) -> AbstractContextManager[Connection]:
        """Check out a connection configured with autocommit=True and dict rows."""

    @contextmanager
    def connection(self) -> Iterator[Connection]:
        """Yield the ambient connection, or check one out for the duration of the block."""
        ambient = _ambient.get()
        if ambient is not None and ambient[0] is self:
            yield ambient[1]
            return
        with self._acquire() as conn:
            token = _ambient.set((self, conn))
            try:
                yield conn
            finally:
                _ambient.reset(token)

    @contextmanager
    def transaction(self) -> Iterator[Connection]:
        """Run the block in a transaction; nested calls become savepoints of the outer one."""
        with self.connection() as conn, conn.transaction():
            yield conn

    def ping(self) -> None:
        with self.connection() as conn:
            conn.execute("SELECT 1")

    def close(self) -> None:
        """Release held resources. Nothing to release by default."""


class PooledDatabase(Database):
    def __init__(self, conninfo: str, *, min_size: int = 1, max_size: int = 5, timeout: float = 10.0) -> None:
        self._pool = ConnectionPool(
            conninfo,
            min_size=min_size,
            max_size=max_size,
            timeout=timeout,
            kwargs={"autocommit": True, "row_factory": dict_row},
            check=ConnectionPool.check_connection,
            name="atlas",
            open=False,
        )
        # Do not block start-up: connections are created in the background.
        self._pool.open(wait=False)

    @contextmanager
    def _acquire(self) -> Iterator[Connection]:
        with self._pool.connection() as conn:
            yield conn

    def close(self) -> None:
        self._pool.close()


class SingleConnectionDatabase(Database):
    """Wraps one existing connection (tests and scripts). The caller owns and closes it."""

    def __init__(self, conn: Connection) -> None:
        self._conn = conn

    @contextmanager
    def _acquire(self) -> Iterator[Connection]:
        yield self._conn
