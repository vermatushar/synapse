"""Authentication middleware (stub).

Future implementation will verify API keys or JWTs on protected routes.
"""
from __future__ import annotations

from fastapi import Request


async def auth_middleware(request: Request, call_next):
    """Pass-through auth middleware (stub)."""
    # TODO: implement API key / JWT verification
    response = await call_next(request)
    return response
