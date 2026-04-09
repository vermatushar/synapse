# packages/synapse-sdk/tests/core/test_config.py
"""Tests for synapse.core.config."""
import os
import pytest


def test_default_config():
    from synapse.core.config import SynapseConfig

    config = SynapseConfig(database_url="sqlite+aiosqlite:///test.db")
    assert config.database_url == "sqlite+aiosqlite:///test.db"
    assert config.classifier_model == "claude-haiku-4-5-20251001"
    assert config.classifier_provider == "anthropic"
    assert config.embedding_model == "gemini-embedding-001"
    assert config.embedding_dimensions == 3072
    assert config.redis_url is None
    assert config.job_concurrency == 10
    assert config.server_port == 8000
    assert "task_failure" in config.enabled_signals
    assert len(config.enabled_signals) == 8
    assert "hallucination" in config.enabled_signals


def test_config_from_env(monkeypatch):
    from synapse.core.config import SynapseConfig

    monkeypatch.setenv("SYNAPSE_DATABASE_URL", "postgresql+asyncpg://localhost/synapse")
    monkeypatch.setenv("SYNAPSE_CLASSIFIER_MODEL", "gpt-4o-mini")
    monkeypatch.setenv("SYNAPSE_REDIS_URL", "redis://localhost:6379")
    monkeypatch.setenv("SYNAPSE_SERVER_PORT", "9000")

    config = SynapseConfig.from_env()
    assert config.database_url == "postgresql+asyncpg://localhost/synapse"
    assert config.classifier_model == "gpt-4o-mini"
    assert config.redis_url == "redis://localhost:6379"
    assert config.server_port == 9000


def test_config_from_env_requires_database_url(monkeypatch):
    from synapse.core.config import SynapseConfig

    monkeypatch.delenv("SYNAPSE_DATABASE_URL", raising=False)
    with pytest.raises(ValueError, match="SYNAPSE_DATABASE_URL"):
        SynapseConfig.from_env()


def test_monitor_config():
    from synapse.core.config import MonitorConfig

    mc = MonitorConfig(
        classifier_model="claude-haiku-4-5-20251001",
        embedding_model="google/multimodal-embedding",
    )
    assert mc.classifier_model == "claude-haiku-4-5-20251001"


def test_config_is_postgres():
    from synapse.core.config import SynapseConfig

    pg = SynapseConfig(database_url="postgresql+asyncpg://localhost/synapse")
    assert pg.is_postgres is True

    sq = SynapseConfig(database_url="sqlite+aiosqlite:///test.db")
    assert sq.is_postgres is False
