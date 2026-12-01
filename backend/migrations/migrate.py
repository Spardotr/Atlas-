"""Apply the numbered SQL migrations in this folder, in order, and record each in schema_migrations.

Usage (reads DATABASE_URL):  python migrations/migrate.py

Each file runs in its own transaction. A migration that was already applied must never change:
the runner stores a checksum and refuses to continue if the file differs. Create a new file instead.
"""

from __future__ import annotations

import hashlib
import logging
import os
import re
import sys
import time
from dataclasses import dataclass
from pathlib import Path

import psycopg

MIGRATIONS_DIR = Path(__file__).resolve().parent
FILENAME = re.compile(r"^(?P<version>\d{3})_[a-z0-9_]+\.sql$")
# Serializes concurrent runners (several backend replicas starting at once).
ADVISORY_LOCK_KEY = 4_120_250_001
CONNECT_ATTEMPTS = 10
CONNECT_RETRY_SECONDS = 3

logger = logging.getLogger("atlas.migrations")


class MigrationError(RuntimeError):
    pass


@dataclass(frozen=True)
class Migration:
    version: str
    filename: str
    sql: str

    @property
    def checksum(self) -> str:
        return hashlib.sha256(self.sql.encode("utf-8")).hexdigest()


def discover_migrations(directory: Path = MIGRATIONS_DIR) -> list[Migration]:
    migrations: list[Migration] = []
    seen: dict[str, str] = {}
    for path in sorted(directory.glob("*.sql")):
        match = FILENAME.match(path.name)
        if match is None:
            raise MigrationError(f"Invalid migration filename {path.name}: expected NNN_snake_case.sql")
        version = match["version"]
        if version in seen:
            raise MigrationError(f"Duplicate migration number {version}: {seen[version]} and {path.name}")
        seen[version] = path.name
        migrations.append(Migration(version, path.name, path.read_text(encoding="utf-8")))
    return migrations


def apply_migrations(conninfo: str, directory: Path = MIGRATIONS_DIR) -> list[str]:
    """Apply pending migrations and return the filenames applied by this call."""
    migrations = discover_migrations(directory)
    applied_now: list[str] = []
    with psycopg.connect(conninfo, autocommit=True) as conn:
        conn.execute("SELECT pg_advisory_lock(%s)", (ADVISORY_LOCK_KEY,))
        try:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS schema_migrations (
                    version    text PRIMARY KEY,
                    filename   text NOT NULL,
                    checksum   text NOT NULL,
                    applied_at timestamptz NOT NULL DEFAULT now()
                )
                """
            )
            applied = {
                version: (filename, checksum)
                for version, filename, checksum in conn.execute(
                    "SELECT version, filename, checksum FROM schema_migrations"
                )
            }
            missing = sorted(set(applied) - {m.version for m in migrations})
            if missing:
                names = ", ".join(applied[version][0] for version in missing)
                raise MigrationError(f"Applied migrations are missing from {directory}: {names}")
            for migration in migrations:
                if migration.version in applied:
                    if applied[migration.version][1] != migration.checksum:
                        raise MigrationError(
                            f"{migration.filename} changed after it was applied. "
                            "Never edit an applied migration: create a new one."
                        )
                    continue
                logger.info("Applying %s", migration.filename)
                with conn.transaction():
                    conn.execute(migration.sql)
                    conn.execute(
                        "INSERT INTO schema_migrations (version, filename, checksum) VALUES (%s, %s, %s)",
                        (migration.version, migration.filename, migration.checksum),
                    )
                applied_now.append(migration.filename)
        finally:
            if not conn.closed:
                conn.execute("SELECT pg_advisory_unlock(%s)", (ADVISORY_LOCK_KEY,))
    return applied_now


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s [%(name)s] %(message)s")
    conninfo = os.environ.get("DATABASE_URL", "").strip()
    if not conninfo:
        logger.error("DATABASE_URL is not set")
        return 2
    for attempt in range(1, CONNECT_ATTEMPTS + 1):
        try:
            applied = apply_migrations(conninfo)
            break
        except psycopg.OperationalError as error:
            # The database may still be starting (docker compose, Railway deploys).
            if attempt == CONNECT_ATTEMPTS:
                logger.error("Could not reach the database: %s", type(error).__name__)
                return 1
            logger.warning("Database not reachable (attempt %d/%d); retrying", attempt, CONNECT_ATTEMPTS)
            time.sleep(CONNECT_RETRY_SECONDS)
        except MigrationError as error:
            logger.error("Migration failed: %s", error)
            return 1
        except psycopg.Error as error:
            # Primary message only: the DETAIL line can quote row values.
            logger.error("Migration failed: %s: %s", type(error).__name__, error.diag.message_primary)
            return 1
    logger.info("Database is up to date (%d migration(s) applied now)", len(applied))
    return 0


if __name__ == "__main__":
    sys.exit(main())
