"""Setup shared by every test. pytest loads this file on its own."""

from collections.abc import Iterator

import keyring
import pytest
from keyring.backend import KeyringBackend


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
    """Swap the real Keychain for a fake one during every test.

    autouse means no test has to ask for this, so no test can reach your real
    Keychain by forgetting to.
    """
    real = keyring.get_keyring()
    fake = MemoryKeyring()
    keyring.set_keyring(fake)
    yield fake
    keyring.set_keyring(real)
