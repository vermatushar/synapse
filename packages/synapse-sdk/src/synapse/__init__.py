"""Synapse — Unified agent runtime and monitoring platform."""

__version__ = "0.1.0a1"

from synapse.agent import Agent
from synapse.loops.single import SingleCall
from synapse.runtime.context import DelegationDepthExceededError
from synapse.runtime.runner import run
from synapse.runtime.sweep import sweep
from synapse.tool import tool
from synapse.core.config import MonitorConfig, SynapseConfig
from synapse.core.experiments import assign_variant_from_hash, compute_sticky_hash
from synapse.core.types import (
    AlertEvent,
    AlertRule,
    Experiment,
    ExperimentVariant,
    SearchQuery,
    SearchResult,
    SignalResult,
    VariantAssignment,
)
from synapse.types import (
    CreateRunResult,
    IdempotencyConflictError,
    RunAlreadyActiveError,
)

# bridge() requires FastAPI (pip install synapse[bridge]).
# We must bind it at module level to shadow the subpackage name —
# __getattr__ can't override subpackage resolution.
# Only catch the specific missing-dependency error; real bridge bugs
# propagate normally.
try:
    from synapse.bridge import bridge
except ImportError as _err:
    if "fastapi" in str(_err).lower() or "uvicorn" in str(_err).lower():
        _missing_err = _err

        def bridge(*args, **kwargs):  # type: ignore[misc]
            """Stub — raises when bridge extras are not installed."""
            raise ImportError(
                "bridge requires optional dependencies. Install with: pip install 'synapse[bridge]'"
            ) from _missing_err
    else:
        raise

__all__ = [
    "Agent",
    "AlertEvent",
    "AlertRule",
    "CreateRunResult",
    "DelegationDepthExceededError",
    "Experiment",
    "ExperimentVariant",
    "IdempotencyConflictError",
    "MonitorConfig",
    "RunAlreadyActiveError",
    "SearchQuery",
    "SearchResult",
    "SignalResult",
    "SingleCall",
    "SynapseConfig",
    "VariantAssignment",
    "assign_variant_from_hash",
    "bridge",
    "compute_sticky_hash",
    "run",
    "sweep",
    "tool",
]
