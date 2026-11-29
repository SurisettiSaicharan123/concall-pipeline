"""HTTP helpers: browser-like headers, per-host throttle, retries with backoff."""
from __future__ import annotations

import asyncio
import logging
import random
import time

import httpx

log = logging.getLogger("http")

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36")


def browser_headers(referer: str, origin: str | None = None) -> dict:
    h = {
        "User-Agent": UA,
        "Accept": "application/json, text/plain, */*",
        "Accept-Language": "en-US,en;q=0.9",
        "Referer": referer,
    }
    if origin:
        h["Origin"] = origin
    return h


class Throttle:
    """Minimum gap between requests to one host (be polite to the exchanges)."""

    def __init__(self, min_interval: float):
        self.min = min_interval
        self._t = 0.0
        self._lock = asyncio.Lock()

    async def wait(self):
        async with self._lock:
            gap = self._t + self.min - time.monotonic()
            if gap > 0:
                await asyncio.sleep(gap)
            self._t = time.monotonic()


async def request(client: httpx.AsyncClient, method: str, url: str, *, throttle: Throttle | None = None,
                  retries: int = 4, on_forbidden=None, **kw) -> httpx.Response:
    delay, last = 1.5, None
    for attempt in range(retries + 1):
        try:
            if throttle:
                await throttle.wait()
            r = await client.request(method, url, **kw)
            if r.status_code in (401, 403) and on_forbidden and attempt < retries:
                log.warning("%s -> %s, refreshing session", url, r.status_code)
                await on_forbidden()
                last = f"HTTP {r.status_code}"
            elif r.status_code == 429 or r.status_code >= 500:
                ra = r.headers.get("retry-after", "")
                delay = float(ra) if ra.isdigit() else delay
                last = f"HTTP {r.status_code}"
            else:
                return r
        except httpx.TransportError as e:
            last = repr(e)
        if attempt < retries:
            await asyncio.sleep(delay + random.random())
            delay = min(delay * 2, 60)
    raise RuntimeError(f"giving up on {url}: {last}")
