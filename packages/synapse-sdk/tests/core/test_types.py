"""Tests for synapse.core monitoring types."""

import pytest

from synapse.core.types import (
    AlertEvent,
    AlertMode,
    AlertRule,
    ClassifierDef,
    EmbeddingRecord,
    Experiment,
    ExperimentStatus,
    ExperimentVariant,
    SearchQuery,
    SearchResult,
    SignalResult,
    SignalSentiment,
    SignalSource,
    VariantAssignment,
)


class TestSignalSentiment:
    def test_positive(self) -> None:
        assert SignalSentiment.POSITIVE == "positive"

    def test_negative(self) -> None:
        assert SignalSentiment.NEGATIVE == "negative"

    def test_neutral(self) -> None:
        assert SignalSentiment.NEUTRAL == "neutral"


class TestSignalSource:
    def test_built_in(self) -> None:
        assert SignalSource.built_in == "built_in"

    def test_custom(self) -> None:
        assert SignalSource.custom == "custom"

    def test_user_tracked(self) -> None:
        assert SignalSource.user_tracked == "user_tracked"


class TestAlertMode:
    def test_threshold(self) -> None:
        assert AlertMode.threshold == "threshold"

    def test_match(self) -> None:
        assert AlertMode.match == "match"


class TestExperimentStatus:
    def test_active(self) -> None:
        assert ExperimentStatus.active == "active"

    def test_paused(self) -> None:
        assert ExperimentStatus.paused == "paused"

    def test_completed(self) -> None:
        assert ExperimentStatus.completed == "completed"


class TestSignalResult:
    def test_matched_true(self) -> None:
        result = SignalResult(
            signal_name="task_failure",
            matched=True,
            confidence=0.95,
            explanation="Clear task failure detected",
        )
        assert result.signal_name == "task_failure"
        assert result.matched is True
        assert result.confidence == 0.95
        assert result.explanation == "Clear task failure detected"

    def test_matched_false(self) -> None:
        result = SignalResult(
            signal_name="user_frustration",
            matched=False,
            confidence=0.1,
        )
        assert result.signal_name == "user_frustration"
        assert result.matched is False
        assert result.confidence == 0.1
        assert result.explanation is None

    def test_confidence_bounds(self) -> None:
        with pytest.raises(Exception):
            SignalResult(signal_name="x", matched=True, confidence=1.5)
        with pytest.raises(Exception):
            SignalResult(signal_name="x", matched=True, confidence=-0.1)


class TestClassifierDef:
    def test_create(self) -> None:
        clf = ClassifierDef(
            signal_name="jailbreaking",
            prompt="Detect jailbreak attempts.",
            source=SignalSource.built_in,
            sentiment=SignalSentiment.NEGATIVE,
        )
        assert clf.signal_name == "jailbreaking"
        assert clf.source == SignalSource.built_in
        assert clf.sentiment == SignalSentiment.NEGATIVE
        assert clf.prompt == "Detect jailbreak attempts."


class TestSearchQuery:
    def test_create(self) -> None:
        query = SearchQuery(
            text="agent failed to complete task",
            limit=10,
        )
        assert query.text == "agent failed to complete task"
        assert query.limit == 10

    def test_defaults(self) -> None:
        query = SearchQuery(text="test query")
        assert query.limit is not None


class TestSearchResult:
    def test_create(self) -> None:
        result = SearchResult(
            run_id="01JQX123",
            relevance_score=0.87,
            snippet="The agent failed after 3 retries.",
        )
        assert result.run_id == "01JQX123"
        assert result.relevance_score == 0.87
        assert result.snippet == "The agent failed after 3 retries."

    def test_relevance_score_bounds(self) -> None:
        with pytest.raises(Exception):
            SearchResult(run_id="x", relevance_score=1.5, snippet="test")
        with pytest.raises(Exception):
            SearchResult(run_id="x", relevance_score=-0.1, snippet="test")


class TestExperiment:
    def test_create_with_variants(self) -> None:
        v1 = ExperimentVariant(name="control", weight=0.5, config={"model": "haiku"})
        v2 = ExperimentVariant(name="treatment", weight=0.5, config={"model": "sonnet"})
        exp = Experiment(
            experiment_id="exp-001",
            name="Model Comparison",
            variants=[v1, v2],
            status=ExperimentStatus.active,
        )
        assert exp.experiment_id == "exp-001"
        assert exp.name == "Model Comparison"
        assert len(exp.variants) == 2
        assert exp.status == ExperimentStatus.active

    def test_variant_attributes(self) -> None:
        v = ExperimentVariant(name="control", weight=0.5, config={"k": "v"})
        assert v.name == "control"
        assert v.weight == 0.5
        assert v.config == {"k": "v"}


class TestVariantAssignment:
    def test_create(self) -> None:
        assignment = VariantAssignment(
            experiment_id="exp-001",
            variant_name="treatment",
            run_id="01JQX999",
        )
        assert assignment.experiment_id == "exp-001"
        assert assignment.variant_name == "treatment"
        assert assignment.run_id == "01JQX999"


class TestAlertRule:
    def test_threshold_mode(self) -> None:
        rule = AlertRule(
            rule_id="rule-001",
            signal_name="task_failure",
            mode=AlertMode.threshold,
            threshold=0.8,
            window_seconds=3600,
        )
        assert rule.rule_id == "rule-001"
        assert rule.signal_name == "task_failure"
        assert rule.mode == AlertMode.threshold
        assert rule.threshold == 0.8
        assert rule.window_seconds == 3600


class TestAlertEvent:
    def test_create(self) -> None:
        event = AlertEvent(
            rule_id="rule-001",
            matched_run_ids=["01JQX888"],
            data={"summary": "task failure detected"},
        )
        assert event.rule_id == "rule-001"
        assert event.matched_run_ids == ["01JQX888"]
        assert event.notification_status == "pending"
        assert event.data["summary"] == "task failure detected"


class TestEmbeddingRecord:
    def test_create(self) -> None:
        record = EmbeddingRecord(
            run_id="01JQX777",
            embedding=[0.1, 0.2, 0.3],
            model="google/multimodal-embedding",
            dimensions=3,
        )
        assert record.run_id == "01JQX777"
        assert record.embedding == [0.1, 0.2, 0.3]
        assert record.model == "google/multimodal-embedding"
        assert record.dimensions == 3
