"""Opens the SQLite database, the same way every time.

SQLite is a library that reads and writes one file. There is no server to
configure, so each program that opens the file has to ask for the behaviour it
wants. Some settings are stored in the file and stay there. Others belong to
the connection and are forgotten when it closes, which is why this module sets
them on every open.
"""

import sqlite3
from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path

# How long a connection waits for another program to finish writing before it
# gives up with "database is locked".
BUSY_TIMEOUT_SECONDS = 5.0


def connect(path: Path) -> sqlite3.Connection:
    """Open the database at path, creating the file and its folder if needed."""
    path.parent.mkdir(parents=True, exist_ok=True)
    # autocommit=True switches off Python's habit of opening transactions on
    # its own. Each statement is saved as it runs, unless the code has opened
    # a transaction itself with transaction() below.
    connection = sqlite3.connect(path, timeout=BUSY_TIMEOUT_SECONDS, autocommit=True)
    # Belongs to the connection. SQLite ignores foreign keys unless asked.
    connection.execute("PRAGMA foreign_keys = ON")
    # Belongs to the file. Write-ahead logging lets readers carry on while a
    # write is in progress.
    connection.execute("PRAGMA journal_mode = WAL")
    return connection


@contextmanager
def transaction(connection: sqlite3.Connection) -> Generator[None]:
    """Group writes so that all of them are saved or none are.

    BEGIN IMMEDIATE takes the write lock at the start. If another program is
    writing, this one waits here for its turn, before it has changed anything,
    instead of failing halfway through.
    """
    connection.execute("BEGIN IMMEDIATE")
    try:
        yield
        connection.execute("COMMIT")
    except BaseException:
        connection.execute("ROLLBACK")
        raise
