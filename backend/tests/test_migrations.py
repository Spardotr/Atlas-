import shutil

import psycopg
import pytest

from migrations.migrate import MIGRATIONS_DIR, MigrationError, apply_migrations, discover_migrations

EXPECTED_TABLES = {
    "schema_migrations",
    # MVP
    "app_user",
    "seedbed",
    "research_line",
    "open_call",
    "call_alert",
    "application",
    "application_number_counter",
    "consent",
    # Support
    "outbox_email",
    "audit_event",
    "change_log",
    # Extension
    "member",
    "project",
    "product",
    "classification",
}

SEEDBED_EXTENSION_COLUMNS = {
    "col_code",
    "un_status",
    "scienti_status",
    "minciencias_category",
    "address",
    "group_email",
    "gruplac_url",
    "website_url",
    "strategic_focus",
    "research_priorities",
    "interdisciplinary_view",
}


def _tables(conninfo):
    with psycopg.connect(conninfo) as conn:
        rows = conn.execute(
            "SELECT table_name FROM information_schema.tables "
            "WHERE table_schema = 'public' AND table_type = 'BASE TABLE'"
        ).fetchall()
    return {name for (name,) in rows}


def _copy_migrations(target, files):
    target.mkdir()
    for path in files:
        shutil.copy(path, target / path.name)
    return target


def test_migrations_create_every_table_on_an_empty_database(scratch_database_url):
    applied = apply_migrations(scratch_database_url)

    assert applied == [migration.filename for migration in discover_migrations()]
    assert _tables(scratch_database_url) == EXPECTED_TABLES


def test_migrations_do_nothing_when_the_database_is_up_to_date(scratch_database_url):
    apply_migrations(scratch_database_url)

    assert apply_migrations(scratch_database_url) == []


def test_latest_migration_applies_on_top_of_the_previous_schema(scratch_database_url, tmp_path):
    files = sorted(MIGRATIONS_DIR.glob("[0-9][0-9][0-9]_*.sql"))
    apply_migrations(scratch_database_url, _copy_migrations(tmp_path / "previous", files[:-1]))

    assert apply_migrations(scratch_database_url) == [files[-1].name]


def test_migrate_refuses_a_migration_edited_after_being_applied(scratch_database_url, tmp_path):
    directory = _copy_migrations(tmp_path / "migrations", sorted(MIGRATIONS_DIR.glob("*.sql")))
    apply_migrations(scratch_database_url, directory)
    first = sorted(directory.glob("*.sql"))[0]
    first.write_text(first.read_text(encoding="utf-8") + "\n-- edited\n", encoding="utf-8")

    with pytest.raises(MigrationError, match="changed after it was applied"):
        apply_migrations(scratch_database_url, directory)


def test_migrate_rejects_badly_named_files(tmp_path):
    (tmp_path / "1_init.sql").write_text("SELECT 1;", encoding="utf-8")

    with pytest.raises(MigrationError, match="Invalid migration filename"):
        discover_migrations(tmp_path)


def test_seedbed_has_the_extension_columns(conn):
    rows = conn.execute(
        "SELECT column_name FROM information_schema.columns WHERE table_name = 'seedbed'"
    ).fetchall()

    assert SEEDBED_EXTENSION_COLUMNS <= {row["column_name"] for row in rows}


def test_migration_005_dates_existing_applications_without_touching_the_change_log(scratch_database_url, tmp_path):
    before = [path for path in sorted(MIGRATIONS_DIR.glob("*.sql")) if path.name < "005"]
    apply_migrations(scratch_database_url, _copy_migrations(tmp_path / "before", before))
    with psycopg.connect(scratch_database_url, autocommit=True) as conn:
        conn.execute(
            """
            INSERT INTO app_user (id, email, role) VALUES
                ('00000000-0000-0000-0000-000000000001', 'a@unal.edu.co', 'student');
            INSERT INTO seedbed (id, name, area, research_group, director_email) VALUES
                ('00000000-0000-0000-0000-000000000002', 'S', 'Materiales', 'G', 'd@unal.edu.co');
            INSERT INTO open_call (id, seedbed_id, term, closes_on, seats) VALUES
                ('00000000-0000-0000-0000-000000000003', '00000000-0000-0000-0000-000000000002', '2026-2', '2026-12-15', 3);
            INSERT INTO consent (id, user_id, purpose, notice_version) VALUES
                ('00000000-0000-0000-0000-000000000004', '00000000-0000-0000-0000-000000000001', 'application', 'v1.0');
            INSERT INTO application (number, call_id, student_id, consent_id, status, submitted_at, decided_at, decided_by)
            SELECT number, '00000000-0000-0000-0000-000000000003', '00000000-0000-0000-0000-000000000001',
                   '00000000-0000-0000-0000-000000000004', status, '2026-11-01 10:00+00', decided_at::timestamptz,
                   CASE WHEN decided_at IS NOT NULL THEN '00000000-0000-0000-0000-000000000001'::uuid END
            FROM (VALUES ('ATL-2026-0001', 'rejected', '2026-11-02 10:00+00'), ('ATL-2026-0002', 'submitted', NULL))
                 AS v (number, status, decided_at);
            """
        )
        logged = conn.execute("SELECT count(*) FROM change_log").fetchone()

        apply_migrations(scratch_database_url)

        rows = conn.execute(
            "SELECT number, status_changed_at = coalesce(decided_at, submitted_at) FROM application ORDER BY number"
        ).fetchall()
        assert rows == [("ATL-2026-0001", True), ("ATL-2026-0002", True)]
        assert conn.execute("SELECT count(*) FROM change_log").fetchone() == logged
