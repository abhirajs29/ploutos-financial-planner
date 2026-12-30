"""Tests for the ploutos command, run the way a person would run it."""

import pytest
from keyring.backend import KeyringBackend
from keyring.errors import KeyringError
from typer.testing import CliRunner, Result

from ploutos.cli import app
from ploutos.keychain import get_secret, has_secret, set_secret

runner = CliRunner()


def run(*args: str, typed: str | None = None) -> Result:
    """Run `ploutos <args>`, typing `typed` at any prompt."""
    return runner.invoke(app, list(args), input=typed)


def stopped_on_purpose(result: Result) -> bool:
    """True if the command chose to stop, False if it crashed.

    The test runner swallows a crash and reports it as exit code 1, so the
    exit code alone cannot tell the two apart.
    """
    return isinstance(result.exception, SystemExit)


def test_help_lists_the_secrets_commands() -> None:
    result = run("--help")

    assert result.exit_code == 0
    assert "secrets" in result.output


def test_secrets_set_stores_what_was_typed() -> None:
    result = run("secrets", "set", "plaid_client_id", typed="abc123\n")

    assert result.exit_code == 0
    assert get_secret("plaid_client_id") == "abc123"


def test_secrets_set_confirms_without_showing_the_value() -> None:
    result = run("secrets", "set", "plaid_client_id", typed="abc123\n")

    assert "6 characters" in result.output
    assert "abc123" not in result.output


def test_secrets_set_refuses_a_name_it_does_not_know() -> None:
    result = run("secrets", "set", "plaid_password", typed="abc123\n")

    assert result.exit_code == 2
    assert not has_secret("plaid_password")


def test_secrets_set_refuses_a_blank_value() -> None:
    result = run("secrets", "set", "plaid_client_id", typed="   \n")

    assert result.exit_code == 1
    assert stopped_on_purpose(result)
    assert "Nothing was stored" in result.output
    assert not has_secret("plaid_client_id")


def test_secrets_check_fails_when_nothing_is_stored() -> None:
    result = run("secrets", "check")

    assert result.exit_code == 1
    assert stopped_on_purpose(result)
    assert "MISSING" in result.output
    assert "secrets set plaid_client_id" in result.output
    assert "secrets set plaid_secret_sandbox" in result.output


def test_secrets_check_passes_once_the_sandbox_keys_are_stored() -> None:
    set_secret("plaid_client_id", "abc123")
    set_secret("plaid_secret_sandbox", "def456")

    result = run("secrets", "check")

    assert result.exit_code == 0
    assert "missing, not needed in sandbox" in result.output


def test_secrets_check_wants_the_production_secret_in_production(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("PLOUTOS_ENV", "production")
    set_secret("plaid_client_id", "abc123")
    set_secret("plaid_secret_sandbox", "def456")

    result = run("secrets", "check")

    assert result.exit_code == 1
    assert "secrets set plaid_secret_production" in result.output


def test_secrets_check_never_shows_a_value() -> None:
    set_secret("plaid_client_id", "abc123")
    set_secret("plaid_secret_sandbox", "def456")

    result = run("secrets", "check")

    assert "abc123" not in result.output
    assert "def456" not in result.output


def test_a_bad_environment_gives_one_plain_line(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("PLOUTOS_ENV", "prod")

    result = run("secrets", "check")

    assert result.exit_code == 2
    assert stopped_on_purpose(result)
    assert "PLOUTOS_ENV" in result.output
    assert "'prod'" in result.output


def test_a_keychain_failure_gives_one_plain_line(
    monkeypatch: pytest.MonkeyPatch, fake_keychain: KeyringBackend
) -> None:
    def refuse(service: str, username: str) -> str | None:
        raise KeyringError("access was denied")

    monkeypatch.setattr(fake_keychain, "get_password", refuse)

    result = run("secrets", "check")

    assert result.exit_code == 1
    assert stopped_on_purpose(result)
    assert "access was denied" in result.output
