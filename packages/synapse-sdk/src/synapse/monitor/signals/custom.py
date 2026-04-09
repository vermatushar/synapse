"""Custom (user-defined) signal classifiers loaded from DB."""
from __future__ import annotations

from synapse.monitor.signals.classifiers.base import LLMClassifier
from synapse.monitor.signals.engine import RunData


class CustomClassifier(LLMClassifier):
    """A user-defined classifier with a custom prompt template."""
    built_in = False

    def __init__(self, name: str, prompt_template: str, sentiment: str = "NEGATIVE") -> None:
        self.name = name
        self.sentiment = sentiment
        self._prompt_template = prompt_template

    def build_prompt(self, run_data: RunData) -> str:
        context = self.format_run_context(run_data)
        prompt = self._prompt_template.replace("{context}", context)
        prompt += '\n\nRespond with JSON only:\n{"matched": true/false, "confidence": 0.0-1.0, "explanation": "brief reason"}'
        return prompt
