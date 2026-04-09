"""SSE event streaming router — real-time dashboard updates."""
from __future__ import annotations

import asyncio
import json

from fastapi import APIRouter, Query, Request
from fastapi.responses import StreamingResponse

router = APIRouter(prefix="/events", tags=["events"])


@router.get("/stream")
async def event_stream(
    request: Request,
    channels: str = Query(default="signals,alerts,runs,jobs"),
):
    """SSE endpoint. Dashboard connects here for real-time updates.
    Subscribes to specified channels on the EventTransport."""

    channel_list = [c.strip() for c in channels.split(",")]

    async def generate():
        queue: asyncio.Queue = asyncio.Queue()
        unsubs = []

        # Subscribe to EventTransport if available
        transport = getattr(request.app.state, "transport", None)
        if transport:
            for channel in channel_list:

                async def handler(data, ch=channel):
                    await queue.put({"channel": ch, "data": data})

                unsub = transport.subscribe(channel, handler)
                unsubs.append(unsub)

        try:
            while True:
                if await request.is_disconnected():
                    break
                try:
                    event = await asyncio.wait_for(queue.get(), timeout=30)
                    yield f"event: {event['channel']}\ndata: {json.dumps(event['data'], default=str)}\n\n"
                except asyncio.TimeoutError:
                    yield ": ping\n\n"
        except asyncio.CancelledError:
            pass
        finally:
            for unsub in unsubs:
                unsub()

    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
