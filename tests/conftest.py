"""Setup shared by every test. pytest loads this file on its own.

Each fixture here is autouse: it applies to every test without being asked
for. Together they keep the tests away from your real Keychain, your real
settings and the logging setup of whichever test ran before.
"""

import logging
from collections.abc import Iterator

import keyring
import pytest
from keyring.backend import KeyringBackend

from ploutos.config import Settings


class MemoryKeyring(KeyringBackend):
    """A keychain that is only a dictionary, gone when the test ends."""

    def __init__(self) -> None:
        super().__init__()
        self._entries: dict[tuple[str, str], str] = {}

    def get_password(self, service: str, username: str) -> str | None:
        return self._entries.get((service, username))

    def set_password(self, service: str, username: str, password: str) -> None:
        self._entries[(service, username)] = password


@pytest.fixture(autouse=True)
def fake_keychain() -> Iterator[KeyringBackend]:
    """Swap the real Keychain for a fake one during every test."""
    real = keyring.get_keyring()
    fake = MemoryKeyring()
    keyring.set_keyring(fake)
    yield fake
    keyring.set_keyring(real)


@pytest.fixture(autouse=True)
def isolated_settings(monkeypatch: pytest.MonkeyPatch) -> None:
    """Hide your own PLOUTOS_ENV and .env file, so tests start from defaults."""
    monkeypatch.delenv("PLOUTOS_ENV", raising=False)
    monkeypatch.setitem(Settings.model_config, "env_file", None)


@pytest.fixture(autouse=True)
def root_logger_restored() -> Iterator[None]:
    """Put the root logger back as it was, since setup_logging() changes it."""
    root = logging.getLogger()
    handlers, level = root.handlers[:], root.level
    yield
    root.handlers[:] = handlers
    root.setLevel(level)
