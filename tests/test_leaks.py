"""Tests for the search that looks for stored secrets in files."""

import subprocess
from pathlib import Path

import pytest
from typer.testing import CliRunner

from ploutos.cli import app
from ploutos.keychain import set_secret
from ploutos.leaks import Leak, files_to_scan, find_leaks

runner = CliRunner()


@pytest.fixture
def project(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """An empty git repository that the command treats as the project.

    Without this, a scan would search the real project, where the made-up
    secrets used by these tests appear in the test files themselves.
    """
    subprocess.run(["git", "init", "--quiet"], cwd=tmp_path, check=True)
    monkeypatch.setattr("ploutos.cli.PROJECT_ROOT", tmp_path)
    return tmp_path


def test_find_leaks_reports_the_secret_the_file_and_the_line(tmp_path: Path) -> None:
    notes = tmp_path / "notes.md"
    notes.write_text("first line\nmy key is s3cretvalue, oops\n")

    leaks = find_leaks([notes], {"plaid_client_id": "s3cretvalue"})

    assert leaks == [Leak("plaid_client_id", notes, 2)]


def test_find_leaks_reports_nothing_for_a_clean_file(tmp_path: Path) -> None:
    notes = tmp_path / "notes.md"
    notes.write_text("nothing to see here\n")

    assert find_leaks([notes], {"plaid_client_id": "s3cretvalue"}) == []


def test_find_leaks_reads_files_that_are_not_text(tmp_path: Path) -> None:
    blob = tmp_path / "blob.bin"
    blob.write_bytes(b"\x00\xff\xfe" + b"s3cretvalue" + b"\x00")

    assert find_leaks([blob], {"plaid_client_id": "s3cretvalue"}) == [
        Leak("plaid_client_id", blob, 1)
    ]


def test_files_to_scan_skips_ignored_files_but_keeps_env_files(project: Path) -> None:
    (project / ".gitignore").write_text("ignored.txt\n.env\n")
    for name in ["kept.txt", "ignored.txt", ".env"]:
        (project / name).write_text("x\n")

    names = {path.name for path in files_to_scan(project)}

    assert names == {".gitignore", "kept.txt", ".env"}


def test_scan_has_nothing_to_look_for_before_any_secret_is_stored() -> None:
    result = runner.invoke(app, ["secrets", "scan"])

    assert result.exit_code == 0
    assert "nothing to look for" in result.output


def test_scan_passes_when_no_file_holds_a_secret(project: Path) -> None:
    set_secret("plaid_client_id", "s3cretvalue")
    (project / "notes.md").write_text("nothing to see here\n")

    result = runner.invoke(app, ["secrets", "scan"])

    assert result.exit_code == 0
    assert "No stored secret appears" in result.output


def test_scan_fails_and_names_the_file_without_showing_the_secret(
    project: Path,
) -> None:
    set_secret("plaid_client_id", "s3cretvalue")
    (project / "notes.md").write_text("my key is s3cretvalue\n")

    result = runner.invoke(app, ["secrets", "scan"])

    assert result.exit_code == 1
    assert isinstance(result.exception, SystemExit)
    assert "FOUND plaid_client_id in notes.md, line 1" in result.output
    assert "s3cretvalue" not in result.output


def test_scan_finds_a_secret_pasted_into_an_ignored_env_file(project: Path) -> None:
    set_secret("plaid_secret_sandbox", "s3cretvalue")
    (project / ".gitignore").write_text(".env\n")
    (project / ".env").write_text("PLAID_SECRET=s3cretvalue\n")

    result = runner.invoke(app, ["secrets", "scan"])

    assert result.exit_code == 1
    assert "FOUND plaid_secret_sandbox in .env, line 1" in result.output
