"""Settings: the non-secret choices that shape a run.

There is one real choice, the environment. Everything else here is worked out
from it, so the Plaid host, the Plaid secret and the database file can never
point at different worlds.

Secrets do not belong here. They live in the macOS Keychain.
"""

from enum import StrEnum
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

# The folder that holds pyproject.toml. This file is src/ploutos/config.py, so
# the project root is two folders up. Anchoring paths here means the app finds
# the same .env and the same data/ folder whichever folder it is started from.
PROJECT_ROOT = Path(__file__).resolve().parents[2]


class Environment(StrEnum):
    """The two worlds Plaid offers. Nothing made in one exists in the other."""

    SANDBOX = "sandbox"
    PRODUCTION = "production"


class Settings(BaseSettings):
    """Reads PLOUTOS_ENV from the shell, or else from .env, or else defaults."""

    model_config = SettingsConfigDict(
        env_prefix="PLOUTOS_",
        env_file=PROJECT_ROOT / ".env",
        frozen=True,
    )

    env: Environment = Environment.SANDBOX

    @property
    def plaid_host(self) -> str:
        """The Plaid server every API call goes to."""
        return f"https://{self.env.value}.plaid.com"

    @property
    def plaid_secret_name(self) -> str:
        """The name of the Keychain entry that holds this environment's secret."""
        return f"plaid_secret_{self.env.value}"

    @property
    def database_path(self) -> Path:
        """The SQLite file for this environment."""
        return PROJECT_ROOT / "data" / f"{self.env.value}.db"
