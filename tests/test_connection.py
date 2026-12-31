"""Tests for opening the database and for transactions."""

import sqlite3
import threading
import time
from collections.abc import Iterator
from contextlib import closing
from pathlib import Path

import pytest

from ploutos.db.connection import connect, transaction


@pytest.fixture
def path(tmp_path: Path) -> Path:
    """Where the test database goes: a folder that does not exist yet."""
    return tmp_path / "data" / "test.db"


@pytest.fixture
def db(path: Path) -> Iterator[sqlite3.Connection]:
    """A fresh database holding one small table, closed when the test ends."""
    with closing(connect(path)) as connection:
        connection.execute("CREATE TABLE notes (id INTEGER PRIMARY KEY, body TEXT)")
        yield connection


def count(connection: sqlite3.Connection) -> int:
    """How many notes this connection can see."""
    return connection.execute("SELECT count(*) FROM notes").fetchone()[0]


def test_connect_creates_the_file_and_its_folder(path: Path) -> None:
    assert not path.parent.exists()

    with closing(connect(path)):
        assert path.is_file()


def test_foreign_keys_are_enforced(db: sqlite3.Connection) -> None:
    db.execute("CREATE TABLE replies (note_id INTEGER REFERENCES notes (id))")

    with pytest.raises(sqlite3.IntegrityError, match="FOREIGN KEY"):
        db.execute("INSERT INTO replies (note_id) VALUES (999)")


def test_write_ahead_logging_is_on(db: sqlite3.Connection) -> None:
    assert db.execute("PRAGMA journal_mode").fetchone()[0] == "wal"


def test_a_write_outside_a_transaction_is_saved_at_once(
    db: sqlite3.Connection, path: Path
) -> None:
    db.execute("INSERT INTO notes (body) VALUES ('hello')")

    assert not db.in_transaction
    with closing(connect(path)) as other:
        assert count(other) == 1


def test_a_transaction_saves_all_of_its_writes(
    db: sqlite3.Connection, path: Path
) -> None:
    with transaction(db):
        db.execute("INSERT INTO notes (body) VALUES ('one')")
        db.execute("INSERT INTO notes (body) VALUES ('two')")

    with closing(connect(path)) as other:
        assert count(other) == 2


def test_a_transaction_that_fails_saves_none_of_its_writes(
    db: sqlite3.Connection,
) -> None:
    with pytest.raises(RuntimeError, match="boom"), transaction(db):
        db.execute("INSERT INTO notes (body) VALUES ('one')")
        raise RuntimeError("boom")

    assert count(db) == 0
    assert not db.in_transaction


def test_others_cannot_see_writes_until_the_transaction_ends(
    db: sqlite3.Connection, path: Path
) -> None:
    with closing(connect(path)) as other:
        with transaction(db):
            db.execute("INSERT INTO notes (body) VALUES ('one')")
            assert count(other) == 0

        assert count(other) == 1


def test_a_second_writer_waits_for_its_turn(db: sqlite3.Connection, path: Path) -> None:
    finished: list[float] = []

    def second_writer() -> None:
        with closing(connect(path)) as other, transaction(other):
            other.execute("INSERT INTO notes (body) VALUES ('second')")
        finished.append(time.monotonic())

    thread = threading.Thread(target=second_writer)
    with transaction(db):
        db.execute("INSERT INTO notes (body) VALUES ('first')")
        thread.start()
        time.sleep(0.2)
        released = time.monotonic()
    thread.join(timeout=10)

    assert count(db) == 2
    assert finished
    assert finished[0] >= released
