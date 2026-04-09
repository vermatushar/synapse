"""Tests for synapse.monitor.signals.engine."""
import pytest
from unittest.mock import AsyncMock, MagicMock
from synapse.core.types import SignalResult


class FakeClassifier:
    def __init__(self, name: str, sentiment: str, matched: bool, confidence: float = 0.9):
        self.name = name
        self.sentiment = sentiment
        self.built_in = True
        self._matched = matched
        self._confidence = confidence

    async def classify(self, run_data, provider):
        return SignalResult(
            signal_name=self.name,
            matched=self._matched,
            confidence=self._confidence,
            explanation=f"{'Detected' if self._matched else 'Not detected'}: {self.name}",
        )


@pytest.fixture
def mock_store():
    store = AsyncMock()
    store.get_run = AsyncMock(return_value=MagicMock(
        id="run_1", status="success", agent_name="test_agent",
        input_data={"user_input": "hello"}, output_data={"answer": "hi"},
        meta={},
    ))
    store.get_traces = AsyncMock(return_value=[
        MagicMock(role="user", content="hello", order_index=0),
        MagicMock(role="assistant", content="hi there", order_index=1),
    ])
    store.get_tool_calls = AsyncMock(return_value=[])
    store.record_signal = AsyncMock()
    return store


@pytest.fixture
def mock_provider():
    return AsyncMock()


async def test_signal_engine_register_and_evaluate(mock_store, mock_provider):
    from synapse.monitor.signals.engine import SignalEngine
    engine = SignalEngine(store=mock_store, provider=mock_provider)
    engine.register(FakeClassifier("task_failure", "NEGATIVE", matched=True))
    engine.register(FakeClassifier("wins", "POSITIVE", matched=False))
    results = await engine.evaluate_run("run_1")
    assert len(results) == 2
    matched = [r for r in results if r.matched]
    assert len(matched) == 1
    assert matched[0].signal_name == "task_failure"


async def test_signal_engine_records_matched_signals(mock_store, mock_provider):
    from synapse.monitor.signals.engine import SignalEngine
    engine = SignalEngine(store=mock_store, provider=mock_provider)
    engine.register(FakeClassifier("task_failure", "NEGATIVE", matched=True))
    await engine.evaluate_run("run_1")
    mock_store.record_signal.assert_called_once()
    call_kwargs = mock_store.record_signal.call_args
    assert call_kwargs[1]["signal_name"] == "task_failure" or call_kwargs[0][1] == "task_failure"


async def test_signal_engine_skips_unmatched(mock_store, mock_provider):
    from synapse.monitor.signals.engine import SignalEngine
    engine = SignalEngine(store=mock_store, provider=mock_provider)
    engine.register(FakeClassifier("wins", "POSITIVE", matched=False))
    results = await engine.evaluate_run("run_1")
    mock_store.record_signal.assert_not_called()


async def test_signal_engine_batch_evaluate(mock_store, mock_provider):
    from synapse.monitor.signals.engine import SignalEngine
    engine = SignalEngine(store=mock_store, provider=mock_provider)
    engine.register(FakeClassifier("task_failure", "NEGATIVE", matched=True))
    results = await engine.evaluate_batch(["run_1", "run_2"])
    assert "run_1" in results
    assert "run_2" in results


async def test_signal_engine_empty_classifiers(mock_store, mock_provider):
    from synapse.monitor.signals.engine import SignalEngine
    engine = SignalEngine(store=mock_store, provider=mock_provider)
    results = await engine.evaluate_run("run_1")
    assert results == []
