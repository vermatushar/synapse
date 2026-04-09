"""Base class for LLM-powered signal classifiers."""
from __future__ import annotations

import json
import logging
from typing import Any

from synapse.core.types import SignalResult
from synapse.monitor.signals.engine import RunData

logger = logging.getLogger(__name__)


class LLMClassifier:
    """Base class for classifiers that use an LLM to analyze run data."""

    name: str = ""
    sentiment: str = "NEGATIVE"
    built_in: bool = True

    def build_prompt(self, run_data: RunData) -> str:
        raise NotImplementedError

    def format_run_context(self, run_data: RunData) -> str:
        lines = [
            f"Agent: {run_data.agent_name}",
            f"Status: {run_data.status}",
            f"User Input: {run_data.user_input}",
            f"Output: {run_data.output}",
            "",
            "Conversation:",
        ]
        for trace in run_data.traces:
            lines.append(f"  [{trace['role']}]: {trace['content'][:500]}")
        if run_data.tool_calls:
            lines.append("")
            lines.append("Tool Calls:")
            for tc in run_data.tool_calls:
                status = "success" if tc.get("success") else "failed"
                lines.append(f"  {tc.get('name', 'unknown')} ({status})")
        return "\n".join(lines)

    async def classify(self, run_data: RunData, provider: Any) -> SignalResult:
        prompt = self.build_prompt(run_data)
        try:
            from synapse.types import Message, Role

            response = await provider.complete(
                messages=[Message(role=Role.USER, content=prompt)]
            )
            return self._parse_response(response.text)
        except Exception:
            logger.exception("LLM classification failed for %s", self.name)
            return SignalResult(
                signal_name=self.name,
                matched=False,
                confidence=0.0,
                explanation="Classification failed due to LLM error",
            )

    def _parse_response(self, text: str) -> SignalResult:
        try:
            start = text.find("{")
            end = text.rfind("}") + 1
            if start >= 0 and end > start:
                data = json.loads(text[start:end])
                return SignalResult(
                    signal_name=self.name,
                    matched=bool(data.get("matched", False)),
                    confidence=float(data.get("confidence", 0.0)),
                    explanation=str(data.get("explanation", "")),
                )
        except (json.JSONDecodeError, ValueError, KeyError):
            pass
        return SignalResult(
            signal_name=self.name,
            matched=False,
            confidence=0.0,
            explanation="Failed to parse classifier response",
        )
