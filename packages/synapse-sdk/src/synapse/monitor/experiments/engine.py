"""A/B experiment analysis — compares variants across signals and usage."""
from __future__ import annotations

import json
import logging
from typing import Any

from synapse.core.types import ExperimentReport, ExperimentSuggestion
from synapse.types import Message, Role

logger = logging.getLogger(__name__)


class ExperimentEngine:
    def __init__(self, store: Any, provider: Any) -> None:
        self._store = store
        self._provider = provider

    async def analyze(self, experiment_id: str) -> ExperimentReport:
        experiment = await self._store.get_experiment(experiment_id)
        runs = await self._store.get_runs_for_experiment(experiment_id)

        variant_runs: dict[str, list] = {}
        for run in runs:
            meta = getattr(run, "meta", {}) or {}
            variant = meta.get("variant", "unknown")
            variant_runs.setdefault(variant, []).append(run)

        variant_stats: dict[str, dict[str, Any]] = {}
        for variant_name, v_runs in variant_runs.items():
            total = len(v_runs)
            successes = sum(
                1 for r in v_runs if getattr(r, "status", "") == "success"
            )
            errors = sum(
                1 for r in v_runs if getattr(r, "status", "") == "error"
            )
            total_tokens = sum(
                (getattr(r, "total_input_tokens", 0) or 0)
                + (getattr(r, "total_output_tokens", 0) or 0)
                for r in v_runs
            )
            total_cost = sum(getattr(r, "total_cost_usd", 0) or 0 for r in v_runs)

            variant_stats[variant_name] = {
                "total_runs": total,
                "success_rate": successes / total if total else 0,
                "error_rate": errors / total if total else 0,
                "avg_tokens": total_tokens / total if total else 0,
                "total_cost_usd": total_cost,
            }

        # Gather signal data per variant
        run_ids = [r.id for r in runs]
        signals_by_run = await self._store.get_signals_for_runs(run_ids)

        for variant_name, v_runs in variant_runs.items():
            signal_counts: dict[str, int] = {}
            for run in v_runs:
                run_signals = signals_by_run.get(run.id, [])
                for sig in run_signals:
                    signal_counts[sig.signal_name] = (
                        signal_counts.get(sig.signal_name, 0) + 1
                    )
            variant_stats[variant_name]["signal_counts"] = signal_counts

        summary = await self._generate_summary(experiment, variant_stats)

        return ExperimentReport(
            experiment_id=experiment_id,
            variant_stats=variant_stats,
            summary=summary,
        )

    async def _generate_summary(
        self, experiment: Any, variant_stats: dict
    ) -> str:
        prompt = (
            "Analyze this A/B experiment and provide a concise summary with "
            "recommendations.\n"
            f"Experiment: {getattr(experiment, 'name', 'unknown')}\n"
            f"Variants: {json.dumps(variant_stats, indent=2, default=str)}\n"
            "Summarize: which variant is performing better and why. "
            "Be specific about metrics."
        )
        try:
            response = await self._provider.complete(
                messages=[Message(role=Role.USER, content=prompt)]
            )
            text = response.text
            # Attempt to parse JSON summary from LLM response
            try:
                start = text.find("{")
                end = text.rfind("}") + 1
                if start >= 0 and end > start:
                    data = json.loads(text[start:end])
                    return data.get("summary", text)
            except (json.JSONDecodeError, ValueError):
                pass
            return text
        except Exception:
            logger.exception("Failed to generate experiment summary")
            return "Analysis summary unavailable"

    async def suggest_experiments(self) -> list[ExperimentSuggestion]:
        return []
