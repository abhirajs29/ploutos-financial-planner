"""Looks for stored secrets that have ended up in a file.

The Keychain holds each secret, so the files can be compared against the real
values without anyone typing a key into a search box or a terminal.
"""

import os
import subprocess
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Leak:
    """One place a secret was found. It names the secret and never holds it."""

    secret_name: str
    path: Path
    line: int


def files_to_scan(root: Path) -> list[Path]:
    """List every file git tracks or would add, plus any .env file.

    Files that git ignores are left out, because they cannot be committed.
    The .env files are the exception: git ignores them, but they are where a
    secret is most likely to be pasted by mistake.
    """
    listed = subprocess.run(
        ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
        cwd=root,
        check=True,
        capture_output=True,
    ).stdout
    # -z separates the names with a zero byte, which no file name can contain.
    named = {root / os.fsdecode(name) for name in listed.split(b"\0") if name}
    return sorted(path for path in named | set(root.glob(".env*")) if path.is_file())


def find_leaks(files: Iterable[Path], secrets: Mapping[str, str]) -> list[Leak]:
    """Search each file for the exact value of each secret."""
    leaks: list[Leak] = []
    for path in files:
        contents = path.read_bytes()
        for name, value in secrets.items():
            position = contents.find(value.encode())
            if position != -1:
                line = contents.count(b"\n", 0, position) + 1
                leaks.append(Leak(name, path, line))
    return leaks
