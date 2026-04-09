# packages/synapse-sdk/tests/core/test_db_models.py
"""Tests for monitoring database models."""
import pytest
from datetime import datetime
from sqlalchemy import create_engine, inspect
from sqlalchemy.orm import Session


def test_signal_record_model():
    from synapse.db.models import SignalRecord, Base
    columns = {c.name for c in SignalRecord.__table__.columns}
    assert "id" in columns
    assert "agent_run_id" in columns
    assert "signal_name" in columns
    assert "sentiment" in columns
    assert "confidence" in columns
    assert "explanation" in columns
    assert "source" in columns
    assert "properties" in columns
    assert "created_at" in columns


def test_embedding_model():
    from synapse.db.models import EmbeddingRecord, Base
    columns = {c.name for c in EmbeddingRecord.__table__.columns}
    assert "id" in columns
    assert "source_id" in columns
    assert "source_type" in columns
    assert "vector" in columns
    assert "embedding_model" in columns
    assert "created_at" in columns


def test_experiment_model():
    from synapse.db.models import ExperimentRecord, Base
    columns = {c.name for c in ExperimentRecord.__table__.columns}
    assert "id" in columns
    assert "name" in columns
    assert "variants" in columns
    assert "allocation" in columns
    assert "status" in columns


def test_variant_assignment_model():
    from synapse.db.models import VariantAssignmentRecord, Base
    columns = {c.name for c in VariantAssignmentRecord.__table__.columns}
    assert "experiment_id" in columns
    assert "tenant_id" in columns
    assert "variant_name" in columns
    assert "sticky_hash" in columns


def test_alert_rule_model():
    from synapse.db.models import AlertRuleRecord, Base
    columns = {c.name for c in AlertRuleRecord.__table__.columns}
    assert "id" in columns
    assert "name" in columns
    assert "signal_name" in columns
    assert "mode" in columns
    assert "config" in columns
    assert "notification_channel" in columns
    assert "enabled" in columns


def test_alert_event_model():
    from synapse.db.models import AlertEventRecord, Base
    columns = {c.name for c in AlertEventRecord.__table__.columns}
    assert "rule_id" in columns
    assert "triggered_at" in columns
    assert "matched_run_ids" in columns
    assert "notification_status" in columns


def test_job_record_model():
    from synapse.db.models import JobRecord, Base
    columns = {c.name for c in JobRecord.__table__.columns}
    assert "id" in columns
    assert "queue" in columns
    assert "handler" in columns
    assert "payload" in columns
    assert "retry_policy" in columns
    assert "status" in columns
    assert "attempt" in columns
    assert "heartbeat_at" in columns
    assert "next_retry_at" in columns


def test_all_tables_create(tmp_path):
    """Verify all tables can be created in SQLite."""
    from sqlalchemy import create_engine
    from synapse.db.models import Base

    engine = create_engine(f"sqlite:///{tmp_path}/test.db")
    Base.metadata.create_all(engine)

    inspector = inspect(engine)
    tables = inspector.get_table_names()

    # Core runtime tables
    assert "agent_runs" in tables
    assert "react_traces" in tables
    assert "tool_calls" in tables

    # New monitoring tables
    assert "signals" in tables
    assert "embeddings" in tables
    assert "experiments" in tables
    assert "variant_assignments" in tables
    assert "alert_rules" in tables
    assert "alert_events" in tables
    assert "jobs" in tables
