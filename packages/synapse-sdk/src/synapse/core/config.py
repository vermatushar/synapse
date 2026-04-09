# packages/synapse-sdk/src/synapse/core/config.py
"""Synapse configuration."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Any, Callable

from .constants import (
    DEFAULT_CLASSIFIER_MODEL,
    DEFAULT_EMBEDDING_DIMENSIONS,
    DEFAULT_EMBEDDING_MODEL,
    DEFAULT_ENABLED_SIGNALS,
    DEFAULT_JOB_CONCURRENCY,
    DEFAULT_SERVER_PORT,
    DEFAULT_DASHBOARD_PORT,
)


@dataclass
class MonitorConfig:
    """Configuration for the embedded monitoring pipeline."""

    classifier_model: str = DEFAULT_CLASSIFIER_MODEL
    classifier_provider: str = "anthropic"
    embedding_model: str = DEFAULT_EMBEDDING_MODEL
    embedding_dimensions: int = DEFAULT_EMBEDDING_DIMENSIONS
    alert_channels: list[dict[str, Any]] = field(default_factory=list)
    enabled_signals: list[str] = field(default_factory=lambda: DEFAULT_ENABLED_SIGNALS.copy())


@dataclass
class SynapseConfig:
    """Top-level Synapse configuration."""

    # Database
    database_url: str
    database_options: dict[str, Any] | None = None

    # Monitoring LLM
    classifier_model: str = DEFAULT_CLASSIFIER_MODEL
    classifier_provider: str = "anthropic"
    search_model: str | None = None
    search_provider: str | None = None

    # Embeddings
    embedding_model: str = DEFAULT_EMBEDDING_MODEL
    embedding_dimensions: int = DEFAULT_EMBEDDING_DIMENSIONS

    # Event transport
    redis_url: str | None = None

    # Jobs
    job_concurrency: int = DEFAULT_JOB_CONCURRENCY

    # Alerts
    alert_channels: list[dict[str, Any]] = field(default_factory=list)

    # Server
    server_port: int = DEFAULT_SERVER_PORT
    dashboard_port: int = DEFAULT_DASHBOARD_PORT

    # Signals
    enabled_signals: list[str] = field(default_factory=lambda: DEFAULT_ENABLED_SIGNALS.copy())

    # Redaction
    redact: Callable[[str], str] | None = None

    @property
    def is_postgres(self) -> bool:
        return self.database_url.startswith("postgresql")

    @classmethod
    def from_env(cls) -> SynapseConfig:
        database_url = os.environ.get("SYNAPSE_DATABASE_URL")
        if not database_url:
            raise ValueError("SYNAPSE_DATABASE_URL environment variable is required")

        return cls(
            database_url=database_url,
            classifier_model=os.environ.get("SYNAPSE_CLASSIFIER_MODEL", DEFAULT_CLASSIFIER_MODEL),
            classifier_provider=os.environ.get("SYNAPSE_CLASSIFIER_PROVIDER", "anthropic"),
            embedding_model=os.environ.get("SYNAPSE_EMBEDDING_MODEL", DEFAULT_EMBEDDING_MODEL),
            redis_url=os.environ.get("SYNAPSE_REDIS_URL"),
            server_port=int(os.environ.get("SYNAPSE_SERVER_PORT", str(DEFAULT_SERVER_PORT))),
        )
