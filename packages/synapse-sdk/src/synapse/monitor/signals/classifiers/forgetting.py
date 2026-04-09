"""Classifier for detecting agent forgetting / context loss."""
from __future__ import annotations

from synapse.monitor.signals.engine import RunData

from .base import LLMClassifier


class ForgettingClassifier(LLMClassifier):
    """Detects when an agent forgets or ignores prior context."""

    name = "forgetting"
    sentiment = "NEGATIVE"

    def build_prompt(self, run_data: RunData) -> str:
        context = self.format_run_context(run_data)
        return (
            "Analyze this AI agent interaction and determine if the agent "
            "is FORGETTING or ignoring prior context.\n\n"
            "Signs of forgetting:\n"
            "- Agent contradicts something it said earlier\n"
            "- Agent ignores information the user already provided\n"
            "- Agent asks for information that was already given\n"
            "- Agent loses track of the conversation topic\n"
            "- Agent repeats itself unnecessarily\n"
            "- Agent fails to reference relevant earlier context\n\n"
            f"{context}\n\n"
            'Respond with JSON only: '
            '{"matched": true/false, "confidence": 0.0-1.0, '
            '"explanation": "brief reason"}'
        )
