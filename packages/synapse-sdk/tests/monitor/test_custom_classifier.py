"""Tests for custom (user-defined) signal classifiers."""
import json
import pytest
from unittest.mock import AsyncMock, MagicMock
from synapse.monitor.signals.engine import RunData


def make_run_data():
    return RunData(
        run_id="run_1", agent_name="test", status="success",
        user_input="hello", output="hi",
        traces=[{"role": "user", "content": "hello", "order_index": 0}],
        tool_calls=[], metadata={},
    )


async def test_custom_classifier():
    from synapse.monitor.signals.custom import CustomClassifier
    classifier = CustomClassifier(
        name="off_topic",
        prompt_template="Is this off topic? Context: {context}",
        sentiment="NEGATIVE",
    )
    assert classifier.name == "off_topic"
    assert classifier.built_in is False

    provider = AsyncMock()
    mock_resp = MagicMock()
    mock_resp.text = json.dumps({"matched": True, "confidence": 0.8, "explanation": "Off topic"})
    mock_resp.tool_calls = []
    provider.complete = AsyncMock(return_value=mock_resp)

    result = await classifier.classify(make_run_data(), provider)
    assert result.matched is True
    assert result.signal_name == "off_topic"
