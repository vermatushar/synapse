"""Server configuration helpers."""
from __future__ import annotations

from synapse.core.config import SynapseConfig


def resolve_server_config(config: SynapseConfig | None = None) -> SynapseConfig:
    """Return a concrete SynapseConfig, falling back to env vars."""
    if config is not None:
        return config
    return SynapseConfig.from_env()
