"""Agent strategies — how the agent communicates with the LLM."""

from synapse.strategies.base import Strategy
from synapse.strategies.native import NativeToolCalling

__all__ = ["NativeToolCalling", "Strategy"]
