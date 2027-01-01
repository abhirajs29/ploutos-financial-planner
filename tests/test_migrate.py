"""Tests for the migration runner."""

import hashlib
import sqlite3
from collections.abc import Iterator
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path

import pytest

from ploutos.db.connection import connect
from ploutos.db.migrate import Migration, MigrationError, migrate

NOTES = "CREATE TABLE notes (body TEXT NOT NULL) STRICT;"
FIRST_NOTE = "INSERT INTO notes (body) VALUES ('hello');"


@pytest.fixture
def db(tmp_path: Path) -> Iterator[sqlite3.Connection]:
    """A new, empty database, closed when the test ends."""
    with closing(connect(tmp_path / "test.db")) as connection:
        yield connection


@pytest.fixture
def folder(tmp_path: Path) -> Path:
    """An empty folder for the test to put migration files in."""
    path = tmp_path / "migrations"
    path.mkdir()
    return path


def names(migrations: list[Migration]) -> list[str]:
    return [migration.name for migration in migrations]


def recorded(connection: sqlite3.Connection) -> list[str]:
    """The files the database says it has applied, lowest number first."""
    rows = connection.execute("SELECT name FROM schema_migrations ORDER BY version")
    return [name for (name,) in rows]


def snapshot(connection: sqlite3.Connection) -> list[str]:
    """Every table and row in the database, written out as SQL."""
    return list(connection.iterdump())


def test_a_new_database_runs_every_file(db: sqlite3.Connection, folder: Path) -> None:
    (folder / "0001_notes.sql").write_text(NOTES)
    (folder / "0002_first_note.sql").write_text(FIRST_NOTE)

    ran = migrate(db, folder)

    assert names(ran) == ["0001_notes.sql", "0002_first_note.sql"]
    assert recorded(db) == ["0001_notes.sql", "0002_first_note.sql"]
    assert db.execute("SELECT body FROM notes").fetchall() == [("hello",)]


def test_an_applied_file_is_recorded_with_its_checksum_and_time(
    db: sqlite3.Connection, folder: Path
) -> None:
    (folder / "0001_notes.sql").write_text(NOTES)

    migrate(db, folder)

    version, checksum, applied_at = db.execute(
        "SELECT version, checksum, applied_at FROM schema_migrations"
    ).fetchone()
    assert version == 1
    assert checksum == hashlib.sha256(NOTES.encode()).hexdigest()
    assert datetime.fromisoformat(applied_at).tzinfo == UTC


def test_files_run_in_number_order_not_name_order(
    db: sqlite3.Connection, folder: Path
) -> None:
    # Sorted as text, "10_..." comes before "9_...". The second file needs the
    # table that the first one creates, so the wrong order would fail.
    (folder / "9_notes.sql").write_text(NOTES)
    (folder / "10_first_note.sql").write_text(FIRST_NOTE)

    assert names(migrate(db, folder)) == ["9_notes.sql", "10_first_note.sql"]


def test_a_second_run_does_nothing(db: sqlite3.Connection, folder: Path) -> None:
    (folder / "0001_notes.sql").write_text(NOTES)
    (folder / "0002_first_note.sql").write_text(FIRST_NOTE)
    migrate(db, folder)

    assert migrate(db, folder) == []
    assert db.execute("SELECT count(*) FROM notes").fetchone()[0] == 1


def test_a_later_run_applies_only_the_new_file(
    db: sqlite3.Connection, folder: Path
) -> None:
    (folder / "0001_notes.sql").write_text(NOTES)
    migrate(db, folder)
    (folder / "0002_first_note.sql").write_text(FIRST_NOTE)

    assert names(migrate(db, folder)) == ["0002_first_note.sql"]
    assert recorded(db) == ["0001_notes.sql", "0002_first_note.sql"]


def test_a_failing_file_leaves_the_database_exactly_as_it_was(
    db: sqlite3.Connection, folder: Path
) -> None:
    (folder / "0001_notes.sql").write_text(NOTES)
    migrate(db, folder)
    before = snapshot(db)
    # Two statements that work, then one that does not.
    (folder / "0002_broken.sql").write_text(
        f"CREATE TABLE tags (name TEXT) STRICT; {FIRST_NOTE} CREAT TABLE oops (x);"
    )

    with pytest.raises(MigrationError, match=r"0002_broken\.sql failed"):
        migrate(db, folder)

    assert snapshot(db) == before
    assert not db.in_transaction


def test_files_before_a_failing_one_stay_applied(
    db: sqlite3.Connection, folder: Path
) -> None:
    (folder / "0001_notes.sql").write_text(NOTES)
    (folder / "0002_broken.sql").write_text("CREAT TABLE oops (x);")

    with pytest.raises(MigrationError, match=r"0002_broken\.sql failed"):
        migrate(db, folder)

    assert recorded(db) == ["0001_notes.sql"]


def test_an_edited_file_stops_the_run(db: sqlite3.Connection, folder: Path) -> None:
    (folder / "0001_notes.sql").write_text(NOTES)
    migrate(db, folder)
    before = snapshot(db)
    (folder / "0001_notes.sql").write_text("CREATE TABLE notes (body TEXT) STRICT;")
    (folder / "0002_first_note.sql").write_text(FIRST_NOTE)

    with pytest.raises(MigrationError, match=r"0001_notes\.sql was changed"):
        migrate(db, folder)

    assert snapshot(db) == before


def test_a_misnamed_sql_file_is_refused(db: sqlite3.Connection, folder: Path) -> None:
    (folder / "notes.sql").write_text(NOTES)

    with pytest.raises(MigrationError, match=r"notes\.sql is not named like"):
        migrate(db, folder)


def test_other_files_in_the_folder_are_ignored(
    db: sqlite3.Connection, folder: Path
) -> None:
    (folder / "0001_notes.sql").write_text(NOTES)
    (folder / ".DS_Store").write_bytes(b"\x00")

    assert names(migrate(db, folder)) == ["0001_notes.sql"]
