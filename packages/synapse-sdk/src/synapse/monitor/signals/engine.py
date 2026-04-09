"""Signal detection engine — runs classifiers against completed runs."""
from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any, Protocol, runtime_checkable

from synapse.core.types import SignalResult

logger = logging.getLogger(__name__)


@dataclass
class RunData:
    """All data needed to classify a run."""

    run_id: str
    agent_name: str
    status: str
    user_input: str
    output: str
    traces: list[dict[str, Any]]
    tool_calls: list[dict[str, Any]]
    metadata: dict[str, Any]


@runtime_checkable
class Classifier(Protocol):
    name: str
    sentiment: str
    built_in: bool

    async def classify(self, run_data: RunData, provider: Any) -> SignalResult: ...


class SignalEngine:
    """Orchestrates signal classification for completed runs."""

    def __init__(self, store: Any, provider: Any) -> None:
        self._store = store
        self._provider = provider
        self._classifiers: dict[str, Classifier] = {}

    def register(self, classifier: Classifier) -> None:
        self._classifiers[classifier.name] = classifier

    async def _load_run_data(self, run_id: str) -> RunData:
        run = await self._store.get_run(run_id)
        traces = await self._store.get_traces(run_id)
        tool_calls = await self._store.get_tool_calls(run_id)
        return RunData(
            run_id=run_id,
            agent_name=getattr(run, "agent_name", "unknown"),
            status=getattr(run, "status", "unknown"),
            user_input=getattr(run, "input_data", {}).get("user_input", ""),
            output=getattr(run, "output_data", {}).get("answer", ""),
            traces=[
                {"role": t.role, "content": t.content, "order_index": t.order_index}
                for t in traces
            ],
            tool_calls=[
                {
                    "name": getattr(tc, "tool_name", ""),
                    "params": getattr(tc, "params", {}),
                    "result": getattr(tc, "result", {}),
                    "success": getattr(tc, "success", True),
                }
                for tc in tool_calls
            ],
            metadata=getattr(run, "meta", {}) or {},
        )

    async def evaluate_run(self, run_id: str) -> list[SignalResult]:
        if not self._classifiers:
            return []
        run_data = await self._load_run_data(run_id)
        results: list[SignalResult] = []
        for classifier in self._classifiers.values():
            try:
                result = await classifier.classify(run_data, self._provider)
                results.append(result)
                if result.matched:
                    await self._store.record_signal(
                        run_id=run_id,
                        signal_name=result.signal_name,
                        sentiment=classifier.sentiment,
                        confidence=result.confidence,
                        explanation=result.explanation,
                        source="built_in" if classifier.built_in else "custom",
                    )
            except Exception:
                logger.exception(
                    "Classifier %s failed for run %s", classifier.name, run_id
                )
        return results

    async def evaluate_batch(
        self, run_ids: list[str]
    ) -> dict[str, list[SignalResult]]:
        results: dict[str, list[SignalResult]] = {}
        for run_id in run_ids:
            results[run_id] = await self.evaluate_run(run_id)
        return results
