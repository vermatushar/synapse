"""Monitoring-specific types for the Synapse platform.

These types are separate from the runtime types in synapse.types and are
used exclusively by the monitoring pipeline (signals, search, experiments,
alerts, embeddings).
"""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------


class SignalSentiment(StrEnum):
    """Emotional/quality sentiment of a signal."""

    POSITIVE = "positive"
    NEGATIVE = "negative"
    NEUTRAL = "neutral"


class SignalSource(StrEnum):
    """Where a signal/classifier originated."""

    built_in = "built_in"
    custom = "custom"
    user_tracked = "user_tracked"


class SignalType(StrEnum):
    """Classification of how a signal is evaluated."""

    binary = "binary"
    score = "score"
    categorical = "categorical"


class AlertMode(StrEnum):
    """How an alert rule triggers."""

    threshold = "threshold"
    match = "match"


class ExperimentStatus(StrEnum):
    """Lifecycle state of an A/B experiment."""

    active = "active"
    paused = "paused"
    completed = "completed"


class NotificationStatus(StrEnum):
    """Delivery status of an alert notification."""

    pending = "pending"
    sent = "sent"
    failed = "failed"


# ---------------------------------------------------------------------------
# Signal types
# ---------------------------------------------------------------------------


class SignalResult(BaseModel):
    """Result of running a single signal classifier on a conversation."""

    signal_name: str
    matched: bool
    confidence: float = Field(ge=0.0, le=1.0)
    explanation: str | None = None
    meta: dict[str, Any] = Field(default_factory=dict)


class ClassifierDef(BaseModel):
    """Definition of a signal classifier."""

    signal_name: str
    prompt: str
    source: SignalSource = SignalSource.built_in
    sentiment: SignalSentiment = SignalSentiment.NEUTRAL
    signal_type: SignalType = SignalType.binary
    enabled: bool = True
    meta: dict[str, Any] = Field(default_factory=dict)


# ---------------------------------------------------------------------------
# Search types
# ---------------------------------------------------------------------------


class SearchQuery(BaseModel):
    """Query for semantic search over conversation history."""

    text: str
    limit: int = 20
    min_score: float = Field(default=0.0, ge=0.0, le=1.0)
    filters: dict[str, Any] = Field(default_factory=dict)


class SearchResult(BaseModel):
    """A single result from semantic search."""

    run_id: str
    relevance_score: float = Field(ge=0.0, le=1.0)
    snippet: str
    meta: dict[str, Any] = Field(default_factory=dict)


# ---------------------------------------------------------------------------
# Experiment types
# ---------------------------------------------------------------------------


class ExperimentVariant(BaseModel):
    """A single variant (arm) in an A/B experiment."""

    name: str
    weight: float = Field(default=0.5, ge=0.0, le=1.0)
    config: dict[str, Any] = Field(default_factory=dict)


class Experiment(BaseModel):
    """An A/B experiment definition."""

    experiment_id: str
    name: str
    variants: list[ExperimentVariant]
    status: ExperimentStatus = ExperimentStatus.active
    description: str | None = None
    created_at: datetime | None = None
    meta: dict[str, Any] = Field(default_factory=dict)


class VariantAssignment(BaseModel):
    """Records which variant a run was assigned to."""

    experiment_id: str
    variant_name: str
    run_id: str
    assigned_at: datetime | None = None


class ExperimentReport(BaseModel):
    """Aggregated metrics for an experiment."""

    experiment_id: str
    variant_metrics: dict[str, dict[str, float]] = Field(default_factory=dict)
    variant_stats: dict[str, dict[str, Any]] = Field(default_factory=dict)
    summary: str = ""
    total_runs: int = 0
    generated_at: datetime | None = None


class ExperimentSuggestion(BaseModel):
    """A system-generated suggestion based on experiment results."""

    experiment_id: str
    suggested_variant: str
    rationale: str
    confidence: float = Field(ge=0.0, le=1.0)


# ---------------------------------------------------------------------------
# Alert types
# ---------------------------------------------------------------------------


class AlertRule(BaseModel):
    """Rule that fires an alert when a signal threshold is breached."""

    rule_id: str
    signal_name: str
    mode: AlertMode = AlertMode.threshold
    threshold: float | None = None
    window_seconds: int | None = None
    enabled: bool = True
    meta: dict[str, Any] = Field(default_factory=dict)


class AlertEvent(BaseModel):
    """An alert that was fired by a rule."""

    rule_id: str
    triggered_at: datetime | None = None
    matched_run_ids: list[str] = Field(default_factory=list)
    notification_status: NotificationStatus = NotificationStatus.pending
    data: dict[str, Any] = Field(default_factory=dict)


# ---------------------------------------------------------------------------
# Embedding types
# ---------------------------------------------------------------------------


class EmbeddingRecord(BaseModel):
    """Stored embedding vector for a conversation run."""

    run_id: str
    embedding: list[float]
    model: str
    dimensions: int
    created_at: datetime | None = None


class EmbeddingInput(BaseModel):
    """Input payload for generating an embedding."""

    run_id: str
    text: str
    model: str | None = None
