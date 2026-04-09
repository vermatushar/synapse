"""Tests for server app factory."""
import pytest
from httpx import AsyncClient, ASGITransport


async def test_app_creates_and_serves_health():
    from synapse.server.app import create_app
    from synapse.core.config import SynapseConfig
    config = SynapseConfig(database_url="sqlite+aiosqlite:///test_server.db")
    app = create_app(config)
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/api/v1/health")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "ok"


async def test_app_has_api_routes():
    from synapse.server.app import create_app
    from synapse.core.config import SynapseConfig
    config = SynapseConfig(database_url="sqlite+aiosqlite:///test_server.db")
    app = create_app(config)
    route_paths = [r.path for r in app.routes]
    assert any("/api/v1" in str(p) for p in route_paths)
