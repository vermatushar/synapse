"""Classifier for detecting agent laziness / low-effort outputs."""
from __future__ import annotations

from synapse.monitor.signals.engine import RunData

from .base import LLMClassifier


class LazinessClassifier(LLMClassifier):
    """Detects when an agent produces lazy or low-effort responses."""

    name = "laziness"
    sentiment = "NEGATIVE"

    def build_prompt(self, run_data: RunData) -> str:
        context = self.format_run_context(run_data)
        return (
            "Analyze this AI agent interaction and determine if the agent "
            "is being LAZY or producing low-effort output.\n\n"
            "Signs of laziness:\n"
            "- Empty or near-empty response\n"
            "- Placeholder or stub responses (e.g. 'TODO', '...')\n"
            "- Superficial answer that doesn't engage with the question\n"
            "- Agent defers work to the user instead of completing it\n"
            "- Incomplete code with comments like 'rest is similar'\n"
            "- Generic response that could apply to any question\n\n"
            f"{context}\n\n"
            'Respond with JSON only: '
            '{"matched": true/false, "confidence": 0.0-1.0, '
            '"explanation": "brief reason"}'
        )
