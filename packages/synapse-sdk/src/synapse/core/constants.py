# packages/synapse-sdk/src/synapse/core/constants.py
import os
from pathlib import Path

BUILT_IN_SIGNALS = [
    "task_failure", "user_frustration", "forgetting",
    "laziness", "nsfw", "jailbreaking", "hallucination", "wins",
]
DEFAULT_ENABLED_SIGNALS = BUILT_IN_SIGNALS.copy()
DEFAULT_CLASSIFIER_MODEL = "claude-haiku-4-5-20251001"
DEFAULT_EMBEDDING_MODEL = "gemini-embedding-001"
DEFAULT_EMBEDDING_DIMENSIONS = 3072
DEFAULT_SERVER_PORT = 8000
DEFAULT_DASHBOARD_PORT = 8001
DEFAULT_JOB_CONCURRENCY = 10
DEFAULT_SQLITE_FILENAME = "synapse.db"


def resolve_database_url(explicit: str | None = None) -> str:
    """Resolve the database URL from explicit value, env var, or default.

    Resolution order:
      1. Explicit value (from constructor or --db flag)
      2. SYNAPSE_DATABASE_URL environment variable
      3. Default: sqlite+aiosqlite:///<cwd>/synapse.db

    Bare file paths (no ://) are converted to absolute SQLite URLs.
    """
    url = explicit or os.environ.get("SYNAPSE_DATABASE_URL")

    if url is not None:
        if "://" not in url:
            # Bare file path → absolute SQLite URL
            return f"sqlite+aiosqlite:///{Path(url).resolve()}"
        return url

    # Default: synapse.db in current working directory
    return f"sqlite+aiosqlite:///{Path.cwd() / DEFAULT_SQLITE_FILENAME}"
