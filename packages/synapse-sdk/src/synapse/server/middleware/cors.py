"""CORS configuration helper."""
from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware


def add_cors(app: FastAPI, *, allow_origins: list[str] | None = None) -> None:
    """Add CORS middleware to a FastAPI app.

    Defaults to permissive local-dev settings. Override ``allow_origins``
    for production.
    """
    origins = allow_origins or ["*"]
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
