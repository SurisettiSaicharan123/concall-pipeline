"""Shared filing model, concall classifier and retrying HTTP helper."""
import asyncio, re
from dataclasses import dataclass
from datetime import datetime
import httpx

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0 Safari/537.36")


@dataclass
class Filing:
    source: str      # NSE | BSE
    symbol: str
    company: str
    scrip: str
    filed_at: str    # YYYY-MM-DD
    subject: str
    url: str
    kind: str        # transcript | audio


_TRANSCRIPT = re.compile(r"transcript", re.I)
_CALL = re.compile(r"(earnings|conference|analyst|investor)\s*(/\s*\w+\s*)?(call|meet)|concall|con\.?\s*call", re.I)
_AUDIO = re.compile(r"audio\s*(/\s*video)?\s*(recording|link)|recording", re.I)


def classify(subject: str, attachment: str = "") -> str | None:
    """Return 'transcript', 'audio' or None (not a concall artefact)."""
    text = f"{subject} {attachment}"
    if _TRANSCRIPT.search(text):
        return "transcript"
    if _CALL.search(text) and _AUDIO.search(text):
        return "audio"
    return None


def parse_date(s: str) -> str:
    """Normalise NSE ('2025-07-24 17:39:01' / '24-Jul-2025 ...') and BSE ('2025-07-24T17:39:01.5') dates."""
    s = (s or "").strip()
    m = re.match(r"(\d{4}-\d{2}-\d{2})", s)
    if m:
        return m.group(1)
    try:
        return datetime.strptime(s[:11], "%d-%b-%Y").strftime("%Y-%m-%d")
    except ValueError:
        return s[:10]


async def fetch(client: httpx.AsyncClient, url: str, *, retries=4, **kw) -> httpx.Response:
    """GET with exponential backoff on 403/429/5xx and transport errors."""
    delay = 2.0
    last = None
    for attempt in range(retries):
        try:
            r = await client.get(url, timeout=30, **kw)
            if r.status_code in (403, 429) or r.status_code >= 500:
                last = RuntimeError(f"HTTP {r.status_code} for {url}")
            else:
                r.raise_for_status()
                return r
        except httpx.TransportError as e:
            last = e
        await asyncio.sleep(delay)
        delay *= 2
    raise RuntimeError(f"giving up on {url}: {last}")
