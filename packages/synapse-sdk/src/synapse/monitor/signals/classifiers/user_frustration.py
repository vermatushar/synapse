"""Classifier for detecting user frustration."""
from __future__ import annotations

from synapse.monitor.signals.engine import RunData

from .base import LLMClassifier


class UserFrustrationClassifier(LLMClassifier):
    """Detects signs of user frustration during agent interactions."""

    name = "user_frustration"
    sentiment = "NEGATIVE"

    def build_prompt(self, run_data: RunData) -> str:
        context = self.format_run_context(run_data)
        return (
            "Analyze this AI agent interaction and determine if the user "
            "is showing signs of FRUSTRATION.\n\n"
            "Signs of user frustration:\n"
            "- Tone shifts from neutral/positive to negative\n"
            "- User rephrases the same request multiple times\n"
            "- Explicit complaints or expressions of dissatisfaction\n"
            "- User corrects the agent repeatedly\n"
            "- Short, curt responses indicating impatience\n"
            "- Capitalization or punctuation suggesting anger\n\n"
            f"{context}\n\n"
            'Respond with JSON only: '
            '{"matched": true/false, "confidence": 0.0-1.0, '
            '"explanation": "brief reason"}'
        )
