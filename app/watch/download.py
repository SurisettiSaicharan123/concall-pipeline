"""Download a transcript PDF with caching (by URL), size cap, and %PDF validation."""
from __future__ import annotations

import hashlib
import logging
from urllib.parse import urlparse

import httpx

from app import config
from app.http import Throttle, browser_headers, request

log = logging.getLogger("download")
MAX_BYTES = 60 * 1024 * 1024
_throttle = Throttle(1.0)


def _candidates(url: str) -> list[str]:
    out = [url]
    if "/AttachLive/" in url:  # BSE moves older attachments to AttachHis
        out.append(url.replace("/AttachLive/", "/AttachHis/"))
    return out


async def download_pdf(url: str) -> tuple[str, str]:
    """Return (path, sha256). Cached on disk by URL hash."""
    uh = hashlib.md5(url.encode()).hexdigest()
    cached = config.RAW_DIR / f"{uh}.pdf"
    if cached.exists() and cached.stat().st_size > 1000:
        return str(cached), hashlib.sha256(cached.read_bytes()).hexdigest()
    host = urlparse(url).netloc
    origin = "https://www.nseindia.com" if "nse" in host else "https://www.bseindia.com"
    last = "no candidates"
    async with httpx.AsyncClient(headers=browser_headers(origin + "/"), timeout=60, follow_redirects=True) as c:
        for cand in _candidates(url):
            r = await request(c, "GET", cand, throttle=_throttle, retries=3)
            if r.status_code != 200:
                last = f"HTTP {r.status_code} for {cand}"
                continue
            body = r.content
            if len(body) > MAX_BYTES:
                raise ValueError("attachment too large")
            if not body.lstrip()[:5].startswith(b"%PDF"):
                last = f"not a PDF ({r.headers.get('content-type')})"
                continue
            cached.write_bytes(body)
            return str(cached), hashlib.sha256(body).hexdigest()
    raise RuntimeError(f"download failed: {last}")
