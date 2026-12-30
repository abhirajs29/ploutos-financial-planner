"""Tests for the settings and the environment switch."""

from pathlib import Path

import pytest
from pydantic import ValidationError

from ploutos.config import PROJECT_ROOT, Environment, Settings


@pytest.fixture(autouse=True)
def no_ploutos_env(monkeypatch: pytest.MonkeyPatch) -> None:
    """Hide your own PLOUTOS_ENV, so each test sees only what it sets."""
    monkeypatch.delenv("PLOUTOS_ENV", raising=False)


def load(env_file: Path | None = None) -> Settings:
    """Build settings from the given .env file, never from the real one."""
    # _env_file is a real pydantic-settings option, but pyright cannot see it:
    # it only knows the fields we declared. The comment silences that one error.
    return Settings(_env_file=env_file)  # pyright: ignore[reportCallIssue]


def test_default_environment_is_sandbox() -> None:
    assert load().env is Environment.SANDBOX


def test_sandbox_picks_the_sandbox_host_secret_and_database() -> None:
    settings = load()

    assert settings.plaid_host == "https://sandbox.plaid.com"
    assert settings.plaid_secret_name == "plaid_secret_sandbox"
    assert settings.database_path == PROJECT_ROOT / "data" / "sandbox.db"


def test_production_moves_host_secret_and_database_together(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("PLOUTOS_ENV", "production")

    settings = load()

    assert settings.plaid_host == "https://production.plaid.com"
    assert settings.plaid_secret_name == "plaid_secret_production"
    assert settings.database_path == PROJECT_ROOT / "data" / "production.db"


@pytest.mark.parametrize("value", ["prod", "live", "sandbox2", ""])
def test_unknown_environment_is_refused(
    monkeypatch: pytest.MonkeyPatch, value: str
) -> None:
    monkeypatch.setenv("PLOUTOS_ENV", value)

    with pytest.raises(ValidationError):
        load()


def test_env_file_can_choose_the_environment(tmp_path: Path) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text("PLOUTOS_ENV=production\n")

    assert load(env_file).env is Environment.PRODUCTION


def test_shell_variable_beats_the_env_file(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text("PLOUTOS_ENV=production\n")
    monkeypatch.setenv("PLOUTOS_ENV", "sandbox")

    assert load(env_file).env is Environment.SANDBOX


def test_misspelt_setting_in_env_file_is_refused(tmp_path: Path) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text("PLOUTOS_EVN=production\n")

    with pytest.raises(ValidationError):
        load(env_file)
