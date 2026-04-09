"""Tests for experiment analysis engine."""
import json
import pytest
from unittest.mock import AsyncMock, MagicMock


@pytest.fixture
def mock_store():
    store = AsyncMock()
    store.get_experiment = AsyncMock(return_value=MagicMock(
        id="exp_1", name="model-test", status="active",
        variants=[{"name": "A", "metadata": {"model": "claude"}}, {"name": "B", "metadata": {"model": "gpt-4o"}}],
        allocation={"A": 0.5, "B": 0.5},
    ))
    store.get_runs_for_experiment = AsyncMock(return_value=[
        MagicMock(id="run_1", meta={"experiment_id": "exp_1", "variant": "A"},
                  total_input_tokens=100, total_output_tokens=50, total_cost_usd=0.01, status="success"),
        MagicMock(id="run_2", meta={"experiment_id": "exp_1", "variant": "B"},
                  total_input_tokens=200, total_output_tokens=100, total_cost_usd=0.02, status="error"),
    ])
    store.get_signals_for_runs = AsyncMock(return_value={
        "run_1": [MagicMock(signal_name="wins", matched=True)],
        "run_2": [MagicMock(signal_name="task_failure", matched=True)],
    })
    return store


@pytest.fixture
def mock_provider():
    provider = AsyncMock()
    resp = MagicMock()
    resp.text = json.dumps({"summary": "Variant A (Claude) has 0% failure rate vs Variant B (GPT-4o) at 100%. Recommend Claude."})
    resp.tool_calls = []
    provider.complete = AsyncMock(return_value=resp)
    return provider


async def test_experiment_engine_analyze(mock_store, mock_provider):
    from synapse.monitor.experiments.engine import ExperimentEngine
    engine = ExperimentEngine(store=mock_store, provider=mock_provider)
    report = await engine.analyze("exp_1")
    assert report.experiment_id == "exp_1"
    assert "A" in report.variant_stats
    assert "B" in report.variant_stats
    assert report.summary != ""
