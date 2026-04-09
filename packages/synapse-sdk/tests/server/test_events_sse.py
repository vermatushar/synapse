"""Tests for the SSE event streaming endpoint."""
from __future__ import annotations

import asyncio
import json
from typing import Any

import pytest

from synapse.core.config import SynapseConfig
from synapse.core.events.bus import InProcessTransport
from synapse.server.app import create_app


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_app():
    """Create a test app instance."""
    config = SynapseConfig(database_url="sqlite+aiosqlite:///test_events_sse.db")
    return create_app(config)


def _get_sub_app(app):
    """Find the api_v1 sub-app mounted at /api/v1."""
    for route in app.routes:
        if hasattr(route, "path") and route.path == "/api/v1":
            return route.app
    raise RuntimeError("Could not find /api/v1 sub-app")


def _make_scope(
    path: str = "/api/v1/events/stream",
    query_string: bytes = b"",
) -> dict[str, Any]:
    """Build a minimal ASGI scope for a GET request."""
    return {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": "GET",
        "headers": [],
        "scheme": "http",
        "path": path,
        "raw_path": path.encode(),
        "query_string": query_string,
        "server": ("localhost", 80),
        "client": ("127.0.0.1", 123),
        "root_path": "",
    }


async def _run_sse_stream(
    app,
    *,
    query_string: bytes = b"",
    emit_fn=None,
    max_body_chunks: int = 1,
    timeout: float = 5.0,
) -> tuple[dict, list[bytes]]:
    """Drive the ASGI app for the SSE endpoint, collect response.

    Args:
        app: The FastAPI application.
        query_string: Query string bytes (e.g. b"channels=alerts").
        emit_fn: An async callable invoked after the stream starts, to emit events.
        max_body_chunks: Number of non-empty body chunks to collect before disconnecting.
        timeout: Maximum seconds to wait.

    Returns:
        Tuple of (start_message, list_of_body_bytes).
    """
    scope = _make_scope(query_string=query_string)

    start_message: dict = {}
    body_chunks: list[bytes] = []
    disconnected = asyncio.Event()

    async def receive():
        await disconnected.wait()
        return {"type": "http.disconnect"}

    async def send(message):
        nonlocal start_message
        if message["type"] == "http.response.start":
            start_message = message
        elif message["type"] == "http.response.body":
            body = message.get("body", b"")
            if body:
                body_chunks.append(body)
                if len(body_chunks) >= max_body_chunks:
                    disconnected.set()

    task = asyncio.create_task(app(scope, receive, send))

    if emit_fn:
        # Give the stream a moment to subscribe before emitting
        await asyncio.sleep(0.05)
        await emit_fn()

    try:
        await asyncio.wait_for(task, timeout=timeout)
    except (asyncio.TimeoutError, asyncio.CancelledError):
        disconnected.set()
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass

    return start_message, body_chunks


# ---------------------------------------------------------------------------
# Test: SSE endpoint returns correct content type and headers
# ---------------------------------------------------------------------------


async def test_sse_content_type_and_headers():
    """The /events/stream endpoint returns text/event-stream content type."""
    app = _make_app()
    sub_app = _get_sub_app(app)
    event_transport = InProcessTransport()
    sub_app.state.transport = event_transport

    async def emit():
        await event_transport.emit("signals", {"type": "test"})

    start, _ = await _run_sse_stream(app, emit_fn=emit)

    assert start["status"] == 200
    headers = {k: v for k, v in start["headers"]}
    assert headers[b"content-type"] == b"text/event-stream; charset=utf-8"
    assert headers[b"cache-control"] == b"no-cache"
    assert headers[b"x-accel-buffering"] == b"no"


# ---------------------------------------------------------------------------
# Test: Without transport, endpoint still works (stream opens)
# ---------------------------------------------------------------------------


async def test_sse_no_transport_opens_successfully():
    """Without a transport attached, the stream opens with correct headers.

    Without a transport, the queue never receives events and the stream will
    eventually send a ping after 30s timeout. We verify the stream starts
    with the correct status/headers and then disconnect.
    """
    app = _make_app()
    sub_app = _get_sub_app(app)
    # Ensure there is no transport
    if hasattr(sub_app.state, "transport"):
        del sub_app.state.transport

    scope = _make_scope()
    start_message: dict = {}
    disconnected = asyncio.Event()

    async def receive():
        await disconnected.wait()
        return {"type": "http.disconnect"}

    async def send(message):
        nonlocal start_message
        if message["type"] == "http.response.start":
            start_message = message
            # Got the headers, disconnect immediately
            disconnected.set()

    task = asyncio.create_task(app(scope, receive, send))

    try:
        await asyncio.wait_for(task, timeout=5.0)
    except (asyncio.TimeoutError, asyncio.CancelledError):
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass

    assert start_message["status"] == 200
    headers = {k: v for k, v in start_message["headers"]}
    assert headers[b"content-type"] == b"text/event-stream; charset=utf-8"


# ---------------------------------------------------------------------------
# Test: With InProcessTransport, emitted events arrive in SSE stream
# ---------------------------------------------------------------------------


async def test_sse_receives_events_from_transport():
    """Events emitted on the transport arrive in the SSE stream."""
    app = _make_app()
    sub_app = _get_sub_app(app)
    event_transport = InProcessTransport()
    sub_app.state.transport = event_transport

    async def emit():
        await event_transport.emit(
            "signals", {"signal": "task_failure", "run_id": "run_1"}
        )

    _, body_chunks = await _run_sse_stream(app, emit_fn=emit, max_body_chunks=1)

    assert len(body_chunks) >= 1
    raw = b"".join(body_chunks).decode()

    assert "event: signals" in raw
    assert "task_failure" in raw
    assert "run_1" in raw

    # Verify the data payload is valid JSON
    for line in raw.split("\n"):
        if line.startswith("data: "):
            data = json.loads(line[len("data: "):])
            assert data["signal"] == "task_failure"
            assert data["run_id"] == "run_1"
            break
    else:
        pytest.fail("No data: line found in SSE output")


# ---------------------------------------------------------------------------
# Test: Channel filtering — only subscribed channels are received
# ---------------------------------------------------------------------------


async def test_sse_channel_filtering():
    """Only events on subscribed channels arrive in the SSE stream."""
    app = _make_app()
    sub_app = _get_sub_app(app)
    event_transport = InProcessTransport()
    sub_app.state.transport = event_transport

    async def emit():
        # Emit on a channel NOT subscribed to
        await event_transport.emit("signals", {"should": "not_arrive"})
        # Emit on the subscribed channel
        await event_transport.emit("alerts", {"alert": "threshold_breach"})

    _, body_chunks = await _run_sse_stream(
        app,
        query_string=b"channels=alerts",
        emit_fn=emit,
        max_body_chunks=1,
    )

    raw = b"".join(body_chunks).decode()

    # The alerts event should be present
    assert "event: alerts" in raw
    assert "threshold_breach" in raw
    # The signals event should NOT be present
    assert "not_arrive" not in raw


# ---------------------------------------------------------------------------
# Test: Multiple channels subscription
# ---------------------------------------------------------------------------


async def test_sse_multiple_channels():
    """Subscribing to multiple channels receives events from all of them."""
    app = _make_app()
    sub_app = _get_sub_app(app)
    event_transport = InProcessTransport()
    sub_app.state.transport = event_transport

    async def emit():
        await event_transport.emit("signals", {"type": "signal_event"})
        await event_transport.emit("alerts", {"type": "alert_event"})

    _, body_chunks = await _run_sse_stream(
        app,
        query_string=b"channels=signals,alerts",
        emit_fn=emit,
        max_body_chunks=2,
    )

    raw = b"".join(body_chunks).decode()
    assert "event: signals" in raw
    assert "event: alerts" in raw
    assert "signal_event" in raw
    assert "alert_event" in raw


# ---------------------------------------------------------------------------
# Test: Default channels include signals, alerts, runs, jobs
# ---------------------------------------------------------------------------


async def test_sse_default_channels():
    """Without specifying channels, the default four channels are subscribed."""
    app = _make_app()
    sub_app = _get_sub_app(app)
    event_transport = InProcessTransport()
    sub_app.state.transport = event_transport

    async def emit():
        await event_transport.emit("runs", {"run_id": "run_42", "status": "started"})

    _, body_chunks = await _run_sse_stream(
        app,
        # No channels param — use defaults
        emit_fn=emit,
        max_body_chunks=1,
    )

    raw = b"".join(body_chunks).decode()
    assert "event: runs" in raw
    assert "run_42" in raw


# ---------------------------------------------------------------------------
# Test: Cleanup — unsubscribes on disconnect
# ---------------------------------------------------------------------------


async def test_sse_cleanup_on_disconnect():
    """Handlers are removed from the transport when the client disconnects."""
    app = _make_app()
    sub_app = _get_sub_app(app)
    event_transport = InProcessTransport()
    sub_app.state.transport = event_transport

    scope = _make_scope(query_string=b"channels=signals")
    disconnected = asyncio.Event()

    async def receive():
        await disconnected.wait()
        return {"type": "http.disconnect"}

    body_received = asyncio.Event()

    async def send(message):
        if message["type"] == "http.response.body":
            body = message.get("body", b"")
            if body:
                body_received.set()

    task = asyncio.create_task(app(scope, receive, send))

    # Wait for the handler to be registered
    await asyncio.sleep(0.1)
    assert len(event_transport._handlers.get("signals", [])) == 1

    # Emit an event to move past the queue.get() blocking call
    await event_transport.emit("signals", {"type": "test"})
    await body_received.wait()

    # Signal disconnect
    disconnected.set()

    # Wait for cleanup
    try:
        await asyncio.wait_for(task, timeout=5.0)
    except (asyncio.TimeoutError, asyncio.CancelledError):
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass

    await asyncio.sleep(0.1)
    # The handler should have been unsubscribed
    assert len(event_transport._handlers.get("signals", [])) == 0


# ---------------------------------------------------------------------------
# Test: SSE data format is correct
# ---------------------------------------------------------------------------


async def test_sse_data_format():
    """SSE output follows the event-stream format: 'event: <ch>\\ndata: <json>\\n\\n'."""
    app = _make_app()
    sub_app = _get_sub_app(app)
    event_transport = InProcessTransport()
    sub_app.state.transport = event_transport

    async def emit():
        await event_transport.emit("jobs", {"job_id": "j_1", "status": "complete"})

    _, body_chunks = await _run_sse_stream(
        app,
        query_string=b"channels=jobs",
        emit_fn=emit,
        max_body_chunks=1,
    )

    raw = b"".join(body_chunks).decode()
    lines = raw.strip().split("\n")

    # First line: event field
    assert lines[0].startswith("event: ")
    assert lines[0] == "event: jobs"

    # Second line: data field with valid JSON
    assert lines[1].startswith("data: ")
    payload = json.loads(lines[1][len("data: "):])
    assert payload["job_id"] == "j_1"
    assert payload["status"] == "complete"
