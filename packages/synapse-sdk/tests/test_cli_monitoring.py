"""Tests for monitoring CLI commands."""

from __future__ import annotations

import pytest
from typer.testing import CliRunner


@pytest.fixture
def runner():
    return CliRunner()


def test_signals_command_exists(runner):
    from synapse.cli.main import app

    result = runner.invoke(app, ["signals", "--help"])
    assert result.exit_code == 0
    assert "List detected signals" in result.output


def test_search_command_exists(runner):
    from synapse.cli.main import app

    result = runner.invoke(app, ["search", "--help"])
    assert result.exit_code == 0
    assert "Search" in result.output


def test_experiments_command_exists(runner):
    from synapse.cli.main import app

    result = runner.invoke(app, ["experiments", "--help"])
    assert result.exit_code == 0
    assert "List experiments" in result.output


def test_alerts_command_exists(runner):
    from synapse.cli.main import app

    result = runner.invoke(app, ["alerts", "--help"])
    assert result.exit_code == 0
    assert "List alert rules" in result.output


def test_jobs_command_exists(runner):
    from synapse.cli.main import app

    result = runner.invoke(app, ["jobs", "--help"])
    assert result.exit_code == 0
    assert "List monitoring pipeline jobs" in result.output


def test_jobs_replay_command_exists(runner):
    from synapse.cli.main import app

    result = runner.invoke(app, ["jobs-replay", "--help"])
    assert result.exit_code == 0
    assert "Replay failed" in result.output


def test_signals_backfill_command_exists(runner):
    from synapse.cli.main import app

    result = runner.invoke(app, ["signals-backfill", "--help"])
    assert result.exit_code == 0
    assert "Backfill signal detection" in result.output


def test_search_prints_query(runner, monkeypatch):
    async def _noop(*a, **kw):
        pass

    import synapse.cli.main as cli_mod

    monkeypatch.setattr(cli_mod, "_run_search", _noop)
    from synapse.cli.main import app

    result = runner.invoke(app, ["search", "test query"])
    assert result.exit_code == 0


def test_experiments_prints_header(runner):
    from synapse.cli.main import app

    result = runner.invoke(app, ["experiments"])
    assert result.exit_code == 0
    assert "Experiments" in result.output


def test_alerts_prints_header(runner):
    from synapse.cli.main import app

    result = runner.invoke(app, ["alerts"])
    assert result.exit_code == 0
    assert "Alert Rules" in result.output


def test_jobs_prints_header(runner):
    from synapse.cli.main import app

    result = runner.invoke(app, ["jobs"])
    assert result.exit_code == 0
    assert "Jobs" in result.output


def test_jobs_replay_requires_arg_or_queue(runner):
    from synapse.cli.main import app

    result = runner.invoke(app, ["jobs-replay"])
    assert result.exit_code == 0
    assert "Specify" in result.output or "job_id" in result.output.lower()


def test_jobs_replay_with_job_id(runner):
    from synapse.cli.main import app

    result = runner.invoke(app, ["jobs-replay", "abc-123"])
    assert result.exit_code == 0
    assert "abc-123" in result.output


def test_jobs_replay_with_queue(runner):
    from synapse.cli.main import app

    result = runner.invoke(app, ["jobs-replay", "--queue", "my-queue"])
    assert result.exit_code == 0
    assert "my-queue" in result.output


def test_signals_backfill_prints_params(runner):
    from synapse.cli.main import app

    result = runner.invoke(app, ["signals-backfill", "--since", "2026-01-01", "--signal", "drift"])
    assert result.exit_code == 0
    assert "2026-01-01" in result.output
    assert "drift" in result.output
