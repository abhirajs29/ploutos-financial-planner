"""Secrets, kept in the macOS Keychain and nowhere else.

A secret is anything that lets its holder act as this app: the Plaid client id
and secrets now, and one access token per linked bank later. The Keychain is
the encrypted store macOS already keeps for passwords. A secret that lives
there is never in a file, so it cannot be committed to git by mistake.

Every entry is filed under one service name, which makes them easy to find in
the Keychain Access app.
"""

from enum import StrEnum

import keyring

SERVICE = "ploutos"


class AppSecret(StrEnum):
    """The secrets that identify this app to Plaid. You store these by hand."""

    PLAID_CLIENT_ID = "plaid_client_id"
    PLAID_SECRET_SANDBOX = "plaid_secret_sandbox"
    PLAID_SECRET_PRODUCTION = "plaid_secret_production"


class SecretNotFoundError(LookupError):
    """Raised when a secret that is needed has never been stored."""

    def __init__(self, name: str) -> None:
        super().__init__(f"no secret named {name!r} is stored in the Keychain")
        self.name = name


def set_secret(name: str, value: str) -> None:
    """Store a secret, replacing any earlier value under the same name."""
    # A value pasted from a web page often brings a space or a line break along.
    value = value.strip()
    if not value:
        raise ValueError(f"the value for {name!r} is empty")
    keyring.set_password(SERVICE, name, value)


def get_secret(name: str) -> str:
    """Return a stored secret, or raise SecretNotFoundError."""
    value = keyring.get_password(SERVICE, name)
    if value is None:
        raise SecretNotFoundError(name)
    return value


def has_secret(name: str) -> bool:
    """Say whether a secret is stored, without handing it back."""
    return keyring.get_password(SERVICE, name) is not None
