"""Builds the database's tables from numbered SQL files, each applied once.

A migration is one small, permanent change to the structure of the database,
kept as a file such as 0001_items_accounts.sql. Together the files are the
history of that structure. A new database runs all of them in order. An
existing one runs only the files it has not seen, which it knows from its own
schema_migrations table.

A file that has been applied is never edited. The database keeps a checksum of
each one, a short fingerprint of its contents, and refuses to carry on if a
file no longer matches. A mistake is corrected by adding a new file.

A migration file holds plain SQL and never BEGIN or COMMIT, because the runner
opens and closes the transaction around it.
"""

import hashlib
import re
import sqlite3
from dataclasses import dataclass
from pathlib import Path

from ploutos.db.connection import transaction

# A number, an underscore and a few words: 0001_items_accounts.sql
FILE_NAME = re.compile(r"(\d+)_\w+\.sql")

# The runner creates this table itself rather than from a migration file,
# since it needs the table to know which files have run.
CREATE_SCHEMA_MIGRATIONS = """
    CREATE TABLE IF NOT EXISTS schema_migrations (
        version    INTEGER PRIMARY KEY,
        name       TEXT NOT NULL,
        checksum   TEXT NOT NULL,
        applied_at TEXT NOT NULL
    ) STRICT
"""

RECORD = """
    INSERT INTO schema_migrations (version, name, checksum, applied_at)
    VALUES (?, ?, ?, strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
"""


class MigrationError(Exception):
    """A migration file is misnamed, was edited after it ran, or failed."""


@dataclass(frozen=True)
class Migration:
    """One migration file, as read from disk."""

    version: int
    name: str
    sql: str
    checksum: str


def find_migrations(directory: Path) -> list[Migration]:
    """Read every .sql file in directory, lowest number first."""
    migrations: list[Migration] = []
    for path in directory.glob("*.sql"):
        match = FILE_NAME.fullmatch(path.name)
        if match is None:
            raise MigrationError(f"{path.name} is not named like 0001_what_it_does.sql")
        content = path.read_bytes()
        checksum = hashlib.sha256(content).hexdigest()
        migrations.append(
            Migration(int(match[1]), path.name, content.decode(), checksum)
        )
    return sorted(migrations, key=lambda migration: migration.version)


def migrate(connection: sqlite3.Connection, directory: Path) -> list[Migration]:
    """Apply the files in directory that this database has not run yet.

    Returns the migrations it applied. The list is empty when the database was
    already up to date.
    """
    connection.execute(CREATE_SCHEMA_MIGRATIONS)
    applied: dict[int, str] = dict(
        connection.execute("SELECT version, checksum FROM schema_migrations")
    )
    ran: list[Migration] = []
    for migration in find_migrations(directory):
        if migration.version in applied:
            if applied[migration.version] != migration.checksum:
                raise MigrationError(
                    f"{migration.name} was changed after it was applied;"
                    " put the change in a new file instead"
                )
            continue
        # The file's changes and the row that records them share one
        # transaction, so a file is either applied and recorded or has left
        # no trace at all.
        try:
            with transaction(connection):
                connection.executescript(migration.sql)
                connection.execute(
                    RECORD, (migration.version, migration.name, migration.checksum)
                )
        except sqlite3.Error as error:
            raise MigrationError(f"{migration.name} failed: {error}") from error
        ran.append(migration)
    return ran
