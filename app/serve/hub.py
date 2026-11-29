"""In-memory pub/sub fan-out to WebSocket subscribers."""
from __future__ import annotations

import asyncio
import json
import logging

from fastapi import WebSocket

log = logging.getLogger("hub")


class Hub:
    def __init__(self):
        self.clients: set[WebSocket] = set()

    async def connect(self, ws: WebSocket):
        await ws.accept()
        self.clients.add(ws)

    def disconnect(self, ws: WebSocket):
        self.clients.discard(ws)

    async def broadcast(self, event: dict):
        msg = json.dumps(event, ensure_ascii=False)

        async def send(ws):
            try:
                await asyncio.wait_for(ws.send_text(msg), timeout=5)
            except Exception:
                self.disconnect(ws)  # slow or dead consumer: drop it, never block the pipeline

        await asyncio.gather(*(send(ws) for ws in list(self.clients)))
