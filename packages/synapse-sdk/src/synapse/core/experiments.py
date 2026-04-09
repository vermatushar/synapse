# packages/synapse-sdk/src/synapse/core/experiments.py
"""Experiment variant assignment — sticky bucketing via deterministic hashing."""
from __future__ import annotations

import hashlib


def compute_sticky_hash(experiment_id: str, tenant_id: str) -> str:
    """Deterministic hash for sticky variant assignment.
    Same (experiment_id, tenant_id) always produces the same hash."""
    raw = f"{experiment_id}:{tenant_id}"
    return hashlib.sha256(raw.encode()).hexdigest()


def assign_variant_from_hash(sticky_hash: str, allocation: dict[str, float]) -> str:
    """Assign a variant based on the hash and allocation weights.
    Converts hash to a float in [0, 1) and walks the allocation
    ranges to find which variant the hash falls into.
    """
    hash_int = int(sticky_hash[:8], 16)
    bucket = hash_int / 0xFFFFFFFF
    cumulative = 0.0
    for variant_name, weight in allocation.items():
        cumulative += weight
        if bucket < cumulative:
            return variant_name
    return list(allocation.keys())[-1]
