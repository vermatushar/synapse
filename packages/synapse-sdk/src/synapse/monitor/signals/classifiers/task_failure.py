"""Classifier for detecting task failures."""
from __future__ import annotations

from synapse.monitor.signals.engine import RunData

from .base import LLMClassifier


class TaskFailureClassifier(LLMClassifier):
    """Detects when an agent fails to complete its assigned task."""

    name = "task_failure"
    sentiment = "NEGATIVE"

    def build_prompt(self, run_data: RunData) -> str:
        context = self.format_run_context(run_data)
        return (
            "Analyze this AI agent interaction and determine if the agent "
            "FAILED to complete its task.\n\n"
            "Signs of task failure:\n"
            "- Run ended with error status\n"
            "- Agent gave up or apologized without completing the task\n"
            "- Tool calls failed and agent couldn't recover\n"
            "- Agent's response doesn't address the user's request\n"
            "- Incomplete or truncated response\n\n"
            f"{context}\n\n"
            'Respond with JSON only: '
            '{"matched": true/false, "confidence": 0.0-1.0, '
            '"explanation": "brief reason"}'
        )
