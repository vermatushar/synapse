# packages/synapse-sdk/tests/core/test_experiments.py
"""Tests for synapse.core.experiments — sticky variant assignment."""
import pytest


def test_compute_sticky_hash_deterministic():
    from synapse.core.experiments import compute_sticky_hash
    h1 = compute_sticky_hash("exp_1", "tenant_a")
    h2 = compute_sticky_hash("exp_1", "tenant_a")
    assert h1 == h2


def test_compute_sticky_hash_different_inputs():
    from synapse.core.experiments import compute_sticky_hash
    h1 = compute_sticky_hash("exp_1", "tenant_a")
    h2 = compute_sticky_hash("exp_1", "tenant_b")
    assert h1 != h2


def test_assign_variant_uniform_distribution():
    from synapse.core.experiments import assign_variant_from_hash
    allocation = {"A": 0.5, "B": 0.5}
    for i in range(100):
        from synapse.core.experiments import compute_sticky_hash
        h = compute_sticky_hash("exp_1", f"tenant_{i}")
        variant = assign_variant_from_hash(h, allocation)
        assert variant in ("A", "B")


def test_assign_variant_single_variant():
    from synapse.core.experiments import assign_variant_from_hash, compute_sticky_hash
    allocation = {"A": 1.0}
    h = compute_sticky_hash("exp_1", "tenant_1")
    variant = assign_variant_from_hash(h, allocation)
    assert variant == "A"


def test_assign_variant_three_way_split():
    from synapse.core.experiments import assign_variant_from_hash
    allocation = {"A": 0.33, "B": 0.34, "C": 0.33}
    results = set()
    for i in range(200):
        from synapse.core.experiments import compute_sticky_hash
        h = compute_sticky_hash("exp_1", f"t_{i}")
        results.add(assign_variant_from_hash(h, allocation))
    assert results == {"A", "B", "C"}
