"""Tests for secret storage, run against the fake keychain in conftest.py."""

import keyring
import pytest
from keyring.backend import KeyringBackend

from ploutos.config import Environment, Settings
from ploutos.keychain import (
    SERVICE,
    AppSecret,
    SecretNotFoundError,
    get_secret,
    has_secret,
    set_secret,
)


@pytest.mark.parametrize("env", list(Environment))
def test_every_environment_reads_a_secret_the_keychain_knows(
    env: Environment,
) -> None:
    assert Settings(env=env).plaid_secret_name in set(AppSecret)


def test_tests_never_reach_the_real_keychain() -> None:
    assert type(keyring.get_keyring()).__name__ == "MemoryKeyring"


def test_a_stored_secret_can_be_read_back() -> None:
    set_secret("plaid_client_id", "abc123")

    assert get_secret("plaid_client_id") == "abc123"


def test_secrets_are_filed_under_the_ploutos_service(
    fake_keychain: KeyringBackend,
) -> None:
    set_secret("plaid_client_id", "abc123")

    assert SERVICE == "ploutos"
    assert fake_keychain.get_password("ploutos", "plaid_client_id") == "abc123"


def test_storing_again_replaces_the_old_value() -> None:
    set_secret("plaid_secret_sandbox", "old")
    set_secret("plaid_secret_sandbox", "new")

    assert get_secret("plaid_secret_sandbox") == "new"


def test_reading_a_missing_secret_raises_and_names_it() -> None:
    with pytest.raises(SecretNotFoundError, match="plaid_secret_sandbox"):
        get_secret("plaid_secret_sandbox")


def test_has_secret_reports_whether_a_secret_is_stored() -> None:
    assert not has_secret("plaid_client_id")

    set_secret("plaid_client_id", "abc123")

    assert has_secret("plaid_client_id")


def test_spaces_around_a_pasted_value_are_dropped() -> None:
    set_secret("plaid_client_id", "  abc123\n")

    assert get_secret("plaid_client_id") == "abc123"


@pytest.mark.parametrize(
    "value", ["", "   ", "\n"], ids=["empty", "spaces", "line break"]
)
def test_an_empty_value_is_refused_and_nothing_is_stored(value: str) -> None:
    with pytest.raises(ValueError, match="plaid_client_id"):
        set_secret("plaid_client_id", value)

    assert not has_secret("plaid_client_id")
