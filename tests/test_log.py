"""Tests for log setup and token redaction."""

import logging
from collections.abc import Iterator

import pytest

from ploutos.log import redact, setup_logging

FAKE_ID = "00000000-0000-4000-8000-000000000000"


def fake_token(kind: str = "access", env: str = "sandbox") -> str:
    """A string shaped like a Plaid token.

    It is built from parts so that no token-shaped text sits in this file,
    where a secret scanner could mistake it for a real one.
    """
    return f"{kind}-{env}-{FAKE_ID}"


@pytest.fixture
def root_logger_restored() -> Iterator[None]:
    """Put the root logger back as it was, since setup_logging() changes it."""
    root = logging.getLogger()
    handlers, level = root.handlers[:], root.level
    yield
    root.handlers[:] = handlers
    root.setLevel(level)


@pytest.mark.parametrize("kind", ["access", "public", "link"])
@pytest.mark.parametrize("env", ["sandbox", "development", "production"])
def test_redact_replaces_every_kind_of_token(kind: str, env: str) -> None:
    assert redact(f"got {fake_token(kind, env)} back") == "got [redacted] back"


def test_redact_replaces_every_token_in_a_line() -> None:
    line = f"{fake_token('public')} became {fake_token('access')}"

    assert redact(line) == "[redacted] became [redacted]"


def test_redact_finds_a_token_inside_json() -> None:
    line = f'{{"access_token": "{fake_token()}"}}'

    assert redact(line) == '{"access_token": "[redacted]"}'


def test_redact_finds_a_token_glued_to_other_text() -> None:
    assert redact(f"access_token_{fake_token()}") == "access_token_[redacted]"


def test_redact_leaves_ordinary_text_alone() -> None:
    line = f"public-facing page, link-local address, access-control, id {FAKE_ID}"

    assert redact(line) == line


@pytest.mark.usefixtures("root_logger_restored")
def test_log_line_holding_a_token_comes_out_redacted(
    capsys: pytest.CaptureFixture[str],
) -> None:
    setup_logging()

    logging.getLogger("ploutos.test").info("exchanged %s for an item", fake_token())

    written = capsys.readouterr().err
    assert "exchanged [redacted] for an item" in written
    assert fake_token() not in written


@pytest.mark.usefixtures("root_logger_restored")
def test_token_inside_an_error_is_redacted(
    capsys: pytest.CaptureFixture[str],
) -> None:
    setup_logging()

    try:
        raise ValueError(f"Plaid refused {fake_token()}")
    except ValueError:
        logging.getLogger("ploutos.test").exception("sync failed")

    written = capsys.readouterr().err
    assert "ValueError: Plaid refused [redacted]" in written
    assert fake_token() not in written


@pytest.mark.usefixtures("root_logger_restored")
def test_setting_up_twice_does_not_print_each_line_twice(
    capsys: pytest.CaptureFixture[str],
) -> None:
    setup_logging()
    setup_logging()

    logging.getLogger("ploutos.test").info("one line")

    assert capsys.readouterr().err.count("one line") == 1
