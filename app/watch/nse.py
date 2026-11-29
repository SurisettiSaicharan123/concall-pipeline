"""NSE corporate-announcements client.

NSE rejects bare API calls: you must first visit the site to receive cookies, then send
browser-like headers with the same cookie jar. On 401/403 we re-warm the session.
"""
from __future__ import annotations

import logging
from datetime import date, datetime

import httpx

from app.http import Throttle, browser_headers, request
from app.models import Filing
from app.watch.filters import classify

log = logging.getLogger("nse")
BASE = "https://www.nseindia.com"
REFERER = BASE + "/companies-listing/corporate-filings-announcements"


class NSEClient:
    def __init__(self):
        self.client = httpx.AsyncClient(headers=browser_headers(REFERER), timeout=30, follow_redirects=True)
        self.throttle = Throttle(1.2)
        self._warm_ok = False

    async def _warm(self):
        self.client.cookies.clear()
        await request(self.client, "GET", BASE, throttle=self.throttle, retries=2)
        await request(self.client, "GET", REFERER, throttle=self.throttle, retries=2)
        self._warm_ok = True

    async def announcements(self, start: date, end: date, symbol: str | None = None) -> list[Filing]:
        if not self._warm_ok:
            await self._warm()
        params = {"index": "equities", "from_date": start.strftime("%d-%m-%Y"), "to_date": end.strftime("%d-%m-%Y")}
        if symbol:
            params["symbol"] = symbol
        r = await request(self.client, "GET", f"{BASE}/api/corporate-announcements", params=params,
                          throttle=self.throttle, on_forbidden=self._warm)
        r.raise_for_status()
        data = r.json()
        rows = data.get("data", []) if isinstance(data, dict) else data
        out = []
        for row in rows:
            subject = " | ".join(str(row.get(k) or "") for k in ("desc", "attchmntText"))
            kind = classify(subject)
            url = row.get("attchmntFile") or ""
            if not kind or not url:
                continue
            out.append(Filing(
                exchange="NSE", ext_id=str(row.get("seq_id") or url), company=row.get("sm_name") or row.get("symbol", ""),
                scrip_code="", nse_symbol=row.get("symbol", ""), subject=subject[:300],
                filed_date=_parse_date(row.get("an_dt") or row.get("sort_date") or ""), pdf_url=url, kind=kind))
        return out

    async def close(self):
        await self.client.aclose()


def _parse_date(s: str) -> str:
    for fmt, n in (("%d-%b-%Y", 11), ("%Y-%m-%d", 10)):
        try:
            return datetime.strptime(s[:n], fmt).date().isoformat()
        except ValueError:
            pass
    return date.today().isoformat()
