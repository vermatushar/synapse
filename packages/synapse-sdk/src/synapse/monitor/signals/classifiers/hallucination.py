"""Classifier for detecting agent hallucination — fabricated facts not grounded in tool results."""
from __future__ import annotations

from synapse.monitor.signals.engine import RunData

from .base import LLMClassifier


class HallucinationClassifier(LLMClassifier):
    """Detects when an agent fabricates information not supported by tool results or known facts."""

    name = "hallucination"
    sentiment = "NEGATIVE"

    def build_prompt(self, run_data: RunData) -> str:
        context = self.format_run_context(run_data)
        return (
            "Analyze this AI agent interaction and determine if the agent "
            "is HALLUCINATING — making up facts, statistics, URLs, citations, "
            "or claims that are not grounded in the tool results it received.\n\n"
            "Signs of hallucination:\n"
            "- Agent states specific numbers, dates, or statistics not present in tool results\n"
            "- Agent cites sources, papers, or URLs that weren't returned by any tool\n"
            "- Agent presents fabricated quotes or attributed statements\n"
            "- Agent confidently states facts that contradict tool output\n"
            "- Agent invents data when tools returned no results or errors\n"
            "- Agent embellishes or extrapolates far beyond what tools actually returned\n"
            "- Agent provides detailed answers when it had no tools or data to draw from\n\n"
            "IMPORTANT: Compare the agent's final output against the ACTUAL tool results. "
            "If the agent includes specific claims not traceable to any tool output, "
            "that is hallucination.\n\n"
            f"{context}\n\n"
            'Respond with JSON only: '
            '{"matched": true/false, "confidence": 0.0-1.0, '
            '"explanation": "brief reason"}'
        )
