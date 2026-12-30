"""Tests for the HTTP API and the command that starts it."""

import pytest
from fastapi.testclient import TestClient
from typer.testing import CliRunner

import ploutos
from ploutos.api.app import create_app
from ploutos.cli import app as cli
from ploutos.config import Settings

runner = CliRunner()


def get_health() -> dict[str, str]:
    """Ask a freshly built app for GET /health, without starting a server."""
    response = TestClient(create_app(Settings())).get("/health")
    assert response.status_code == 200
    return response.json()


@pytest.fixture
def started(monkeypatch: pytest.MonkeyPatch) -> dict[str, object]:
    """Swap the real server for a recorder, so `serve` returns at once.

    The dictionary holds the options `serve` asked the server to start with.
    """
    options: dict[str, object] = {}

    def record(app: object, **given: object) -> None:
        options.update(given)

    monkeypatch.setattr("ploutos.cli.uvicorn.run", record)
    return options


def test_health_reports_the_sandbox_environment() -> None:
    assert get_health() == {
        "status": "ok",
        "environment": "sandbox",
        "version": ploutos.__version__,
    }


def test_health_reports_production_when_the_switch_says_so(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("PLOUTOS_ENV", "production")

    assert get_health()["environment"] == "production"


def test_help_lists_serve() -> None:
    assert "serve" in runner.invoke(cli, ["--help"]).output


def test_serve_listens_on_this_mac_only(started: dict[str, object]) -> None:
    result = runner.invoke(cli, ["serve"])

    assert result.exit_code == 0
    assert started["host"] == "127.0.0.1"
    assert started["port"] == 6900


def test_serve_can_use_another_port(started: dict[str, object]) -> None:
    runner.invoke(cli, ["serve", "--port", "9000"])

    assert started["port"] == 9000


def test_serve_sends_the_server_logs_through_ours(
    started: dict[str, object],
) -> None:
    runner.invoke(cli, ["serve"])

    assert started["log_config"] is None


def test_serve_offers_no_way_to_listen_on_another_address(
    started: dict[str, object],
) -> None:
    result = runner.invoke(cli, ["serve", "--host", "0.0.0.0"])

    assert result.exit_code == 2
    assert started == {}
