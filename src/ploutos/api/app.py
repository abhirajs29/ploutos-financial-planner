"""The FastAPI app.

Like cli.py, this is a thin layer. An endpoint reads the request, calls a
function elsewhere in the package and returns the result as JSON.
"""

from typing import Literal

from fastapi import FastAPI
from pydantic import BaseModel

from ploutos import __version__
from ploutos.config import Environment, Settings


class Health(BaseModel):
    """The shape of the answer from GET /health."""

    status: Literal["ok"]
    environment: Environment
    version: str


def create_app(settings: Settings) -> FastAPI:
    """Build the app for the given settings.

    This is a function, not a ready-made object, so a test can build one app
    for sandbox and another for production.
    """
    app = FastAPI(title="Ploutos", version=__version__)

    @app.get("/health")
    def health() -> Health:
        """Say that the server is up and which environment it is running in."""
        return Health(status="ok", environment=settings.env, version=__version__)

    return app
