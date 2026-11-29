"""Provider-agnostic JSON-in/JSON-out LLM client with rate limiting and retries.

Providers: gemini (free tier), openai_compat (Groq / OpenRouter / local), mock (offline tests).
"""
from __future__ import annotations

import asyncio
import json
import logging
import re
import time

import httpx

from app import config

log = logging.getLogger("llm")


def parse_json(text: str) -> dict:
    t = re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.M).strip()
    try:
        return json.loads(t)
    except json.JSONDecodeError:
        a, b = t.find("{"), t.rfind("}")
        if a != -1 and b > a:
            return json.loads(t[a:b + 1])
        raise


class LLM:
    def __init__(self):
        self.provider = config.LLM_PROVIDER
        self.sem = asyncio.Semaphore(config.LLM_CONCURRENCY)
        self._lock = asyncio.Lock()
        self._last = 0.0
        self.client = httpx.AsyncClient(timeout=httpx.Timeout(300, connect=60))
        self.model = {"gemini": config.GEMINI_MODEL, "openai_compat": config.LLM_MODEL}.get(self.provider, "mock")

    async def _pace(self):
        async with self._lock:
            gap = self._last + config.LLM_MIN_INTERVAL - time.monotonic()
            if gap > 0:
                await asyncio.sleep(gap)
            self._last = time.monotonic()

    async def json(self, system: str, prompt: str, retries: int = 3) -> dict:
        """Call the model and return parsed JSON; retries on 429/5xx and on malformed JSON."""
        last: Exception | None = None
        async with self.sem:
            for attempt in range(retries + 1):
                try:
                    await self._pace()
                    return parse_json(await self._call(system, prompt))
                except json.JSONDecodeError as e:
                    last = e
                    log.warning("model returned invalid JSON (attempt %d)", attempt + 1)
                except _Retry as e:
                    last = e
                    await asyncio.sleep(min(e.wait or 5 * 2 ** attempt, 90))
                except httpx.TransportError as e:
                    last = e
                    await asyncio.sleep(3 * 2 ** attempt)
        raise RuntimeError(f"LLM call failed: {last!r}")

    async def _call(self, system: str, prompt: str) -> str:
        if self.provider == "mock":
            from app.summarize.mock import mock_complete
            return mock_complete(prompt)
        if self.provider == "gemini":
            if not config.GEMINI_API_KEY:
                raise RuntimeError("GEMINI_API_KEY not set")
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{config.GEMINI_MODEL}:generateContent"
            r = await self.client.post(url, headers={"x-goog-api-key": config.GEMINI_API_KEY}, json={
                "systemInstruction": {"parts": [{"text": system}]},
                "contents": [{"role": "user", "parts": [{"text": prompt}]}],
                "generationConfig": {"temperature": 0, "responseMimeType": "application/json"}})
            _check(r)
            parts = r.json()["candidates"][0]["content"]["parts"]
            return "".join(p.get("text", "") for p in parts)
        if self.provider == "openai_compat":
            r = await self.client.post(f"{config.LLM_BASE_URL.rstrip('/')}/chat/completions",
                                       headers={"Authorization": f"Bearer {config.LLM_API_KEY}"}, json={
                "model": config.LLM_MODEL, "temperature": 0, "response_format": {"type": "json_object"},
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}]})
            _check(r)
            return r.json()["choices"][0]["message"]["content"]
        raise RuntimeError(f"unknown LLM_PROVIDER {self.provider}")


class _Retry(Exception):
    def __init__(self, msg, wait=None):
        super().__init__(msg)
        self.wait = wait


def _check(r: httpx.Response):
    if r.status_code == 429 or r.status_code >= 500:
        ra = r.headers.get("retry-after", "")
        raise _Retry(f"HTTP {r.status_code}", float(ra) if ra.isdigit() else None)
    if r.status_code >= 400:
        raise RuntimeError(f"HTTP {r.status_code}: {r.text[:300]}")
