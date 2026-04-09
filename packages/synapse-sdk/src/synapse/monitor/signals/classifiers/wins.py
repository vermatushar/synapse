"""Classifier for detecting successful agent interactions (wins)."""
from __future__ import annotations

from synapse.monitor.signals.engine import RunData

from .base import LLMClassifier


class WinsClassifier(LLMClassifier):
    """Detects successful task completions and positive interactions."""

    name = "wins"
    sentiment = "POSITIVE"

    def build_prompt(self, run_data: RunData) -> str:
        context = self.format_run_context(run_data)
        return (
            "Analyze this AI agent interaction and determine if the agent "
            "achieved a WIN — a successful task completion.\n\n"
            "Signs of a win:\n"
            "- Task completed successfully with correct output\n"
            "- User expressed satisfaction or gratitude\n"
            "- All tool calls succeeded and results were used well\n"
            "- Agent provided a thorough, accurate response\n"
            "- Complex multi-step task handled smoothly\n"
            "- Agent recovered gracefully from initial difficulties\n\n"
            f"{context}\n\n"
            'Respond with JSON only: '
            '{"matched": true/false, "confidence": 0.0-1.0, '
            '"explanation": "brief reason"}'
        )
