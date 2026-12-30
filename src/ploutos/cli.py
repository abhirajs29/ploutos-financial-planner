"""The ploutos command.

This file translates between the terminal and the rest of the package. It
reads what you typed, calls the function that does the work, and prints the
result in plain words. The work itself lives in the other modules, so the HTTP
API can call the same functions.
"""

import subprocess
from collections.abc import Generator
from contextlib import contextmanager, suppress
from typing import Annotated

import typer
import uvicorn
from keyring.errors import KeyringError
from pydantic import ValidationError

from ploutos.api.app import create_app
from ploutos.config import PROJECT_ROOT, Settings
from ploutos.keychain import (
    SERVICE,
    AppSecret,
    SecretNotFoundError,
    get_secret,
    has_secret,
    set_secret,
)
from ploutos.leaks import files_to_scan, find_leaks
from ploutos.log import setup_logging

# Exit codes, the number a command hands back to the shell when it ends.
OK = 0
FAILED = 1  # the command ran, and the answer is "no" or "that did not work"
BAD_INPUT = 2  # the command could not run: a wrong argument or a bad setting

# 127.0.0.1 is the address a computer uses to talk to itself. A server that
# listens there cannot be reached by anything else on the Wi-Fi.
LOCAL_ONLY = "127.0.0.1"

# Chosen to stay clear of 8000, 3000 and 3001, which other dev servers on this
# Mac tend to use.
DEFAULT_PORT = 6900

# show_locals stays off. An error report that listed local variables would
# print a secret that had just been typed in.
app = typer.Typer(
    no_args_is_help=True,
    add_completion=False,
    pretty_exceptions_show_locals=False,
)
secrets_app = typer.Typer(
    help="Store and check the keys kept in the macOS Keychain.",
    no_args_is_help=True,
)
app.add_typer(secrets_app, name="secrets")


@app.callback()
def main() -> None:
    """Ploutos: a personal finance tracker built on the Plaid API."""
    setup_logging()


def load_settings() -> Settings:
    """Read the settings, or stop with one plain line for each problem."""
    try:
        return Settings()
    except ValidationError as error:
        for problem in error.errors():
            name = str(problem["loc"][0]).upper()
            if problem["type"] == "extra_forbidden":
                line = f"{name} is not a setting ploutos knows. Check .env."
            else:
                line = f"PLOUTOS_{name}: {problem['msg']} (got {problem['input']!r})."
            typer.echo(f"Settings problem: {line}", err=True)
        raise typer.Exit(code=BAD_INPUT) from None


@contextmanager
def plain_keychain_errors() -> Generator[None]:
    """Turn a Keychain failure into one plain line instead of a traceback."""
    try:
        yield
    except KeyringError as error:
        typer.echo(f"The Keychain could not be used: {error}", err=True)
        raise typer.Exit(code=FAILED) from None


@app.command()
def serve(
    port: Annotated[int, typer.Option(help="The port to listen on.")] = DEFAULT_PORT,
) -> None:
    """Start the API. Only this Mac can reach it."""
    settings = load_settings()
    # log_config=None stops the server installing its own log output, so its
    # lines pass through ours and are redacted like every other line.
    uvicorn.run(create_app(settings), host=LOCAL_ONLY, port=port, log_config=None)


@secrets_app.command("set")
def secrets_set(
    name: Annotated[AppSecret, typer.Argument(help="Which secret to store.")],
) -> None:
    """Store one secret. You are asked for it, and what you type stays hidden."""
    value: str = typer.prompt(f"Value for {name.value} (hidden)", hide_input=True)
    with plain_keychain_errors():
        try:
            set_secret(name.value, value)
        except ValueError:
            typer.echo("That value was empty. Nothing was stored.", err=True)
            raise typer.Exit(code=FAILED) from None
    # The length is a safe way to confirm the paste: it shows that the whole
    # value arrived without showing any of it.
    length = len(value.strip())
    typer.echo(f"Stored {name.value} in the Keychain ({length} characters).")


@secrets_app.command("check")
def secrets_check() -> None:
    """Report which secrets are stored. Their values are never shown."""
    settings = load_settings()
    environment = settings.env.value
    needed = {AppSecret.PLAID_CLIENT_ID.value, settings.plaid_secret_name}
    width = max(len(secret.value) for secret in AppSecret)

    typer.echo(f"Environment: {environment}")
    typer.echo(f'Keychain entries under "{SERVICE}":')
    missing: list[str] = []
    with plain_keychain_errors():
        for secret in AppSecret:
            name = secret.value
            if has_secret(name):
                status = "present"
            elif name in needed:
                status = "MISSING"
                missing.append(name)
            else:
                status = f"missing, not needed in {environment}"
            typer.echo(f"  {name:<{width}}  {status}")

    typer.echo("")
    if missing:
        for name in missing:
            typer.echo(f"Store it with: uv run ploutos secrets set {name}")
        raise typer.Exit(code=FAILED)
    typer.echo(f"Everything {environment} needs is stored.")


@secrets_app.command("scan")
def secrets_scan() -> None:
    """Check that no stored secret has ended up in a file git could commit."""
    stored: dict[str, str] = {}
    with plain_keychain_errors():
        for secret in AppSecret:
            with suppress(SecretNotFoundError):
                stored[secret.value] = get_secret(secret.value)
    if not stored:
        typer.echo("No secrets are stored yet, so there is nothing to look for.")
        return

    try:
        files = files_to_scan(PROJECT_ROOT)
        leaks = find_leaks(files, stored)
    except (OSError, subprocess.CalledProcessError) as error:
        typer.echo(f"The project's files could not be read: {error}", err=True)
        raise typer.Exit(code=FAILED) from None

    typer.echo(f"Looked for: {', '.join(stored)}")
    typer.echo(f"Files checked: {len(files)}")
    if not leaks:
        typer.echo("No stored secret appears in any of them.")
        return

    for leak in leaks:
        where = leak.path.relative_to(PROJECT_ROOT)
        typer.echo(f"FOUND {leak.secret_name} in {where}, line {leak.line}")
    typer.echo("")
    typer.echo("Delete it from the file. If that file was ever committed, pushed")
    typer.echo("or shared, also rotate the key in the Plaid Dashboard.")
    raise typer.Exit(code=FAILED)
