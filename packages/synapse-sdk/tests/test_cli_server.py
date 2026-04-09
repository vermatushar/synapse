"""Tests for the ``synapse server`` CLI command."""
from __future__ import annotations

import pytest
from typer.testing import CliRunner


@pytest.fixture()
def runner() -> CliRunner:
    return CliRunner()


def test_server_command_exists(runner: CliRunner) -> None:
    """``synapse server --help`` should succeed and mention key options."""
    from synapse.cli.main import app

    result = runner.invoke(app, ["server", "--help"])
    assert result.exit_code == 0
    assert "server" in result.output.lower()


def test_server_help_shows_options(runner: CliRunner) -> None:
    """Help text should list all expected CLI flags."""
    from synapse.cli.main import app

    result = runner.invoke(app, ["server", "--help"])
    assert result.exit_code == 0
    assert "--port" in result.output
    assert "--db" in result.output
    assert "--workers" in result.output
    assert "--redis" in result.output
    assert "--classifier-model" in result.output
    assert "--embedding-model" in result.output


def test_server_help_shows_default_port(runner: CliRunner) -> None:
    """The default server port from constants should appear in help."""
    from synapse.cli.main import app
    from synapse.core.constants import DEFAULT_SERVER_PORT

    result = runner.invoke(app, ["server", "--help"])
    assert result.exit_code == 0
    assert str(DEFAULT_SERVER_PORT) in result.output


def test_version_command(runner: CliRunner) -> None:
    """``synapse --version`` should print the version string."""
    from synapse.cli.main import app

    result = runner.invoke(app, ["--version"])
    assert result.exit_code == 0
    assert "synapse" in result.output.lower()
