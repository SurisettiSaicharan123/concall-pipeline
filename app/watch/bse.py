"""BSE announcements API client (api.bseindia.com). Needs Origin/Referer headers; paged 50 rows at a time."""
from __future__ import annotations

import logging
from datetime import date

import httpx

from app.http import Throttle, browser_headers, request
from app.models import Filing
from app.watch.filters import classify

log = logging.getLogger("bse")
API = "https://api.bseindia.com/BseIndiaAPI/api/AnnSubCategoryGetData/w"
ATTACH = "https://www.bseindia.com/xml-data/corpfiling/AttachLive/"


class BSEClient:
    def __init__(self):
        self.client = httpx.AsyncClient(headers=browser_headers("https://www.bseindia.com/", "https://www.bseindia.com"),
                                        timeout=30, follow_redirects=True)
        self.throttle = Throttle(1.0)

    async def announcements(self, start: date, end: date, scrip: str = "", max_pages: int = 40) -> list[Filing]:
        out, page = [], 1
        while page <= max_pages:
            params = {"pageno": page, "strCat": "-1", "strPrevDate": start.strftime("%Y%m%d"),
                      "strScrip": scrip, "strSearch": "P", "strToDate": end.strftime("%Y%m%d"),
                      "strType": "C", "subcategory": "-1"}
            r = await request(self.client, "GET", API, params=params, throttle=self.throttle)
            r.raise_for_status()
            data = r.json()
            rows = data.get("Table") or []
            if not rows:
                break
            for row in rows:
                subject = " | ".join(str(row.get(k) or "") for k in ("NEWSSUB", "HEADLINE", "SUBCATNAME", "CATEGORYNAME"))
                kind = classify(subject)
                att = (row.get("ATTACHMENTNAME") or "").strip()
                if not kind or not att:
                    continue
                out.append(Filing(
                    exchange="BSE", ext_id=str(row.get("NEWSID") or att), company=row.get("SLONGNAME") or "",
                    scrip_code=str(row.get("SCRIP_CD") or ""), nse_symbol="", subject=subject[:300],
                    filed_date=str(row.get("NEWS_DT") or row.get("DT_TM") or "")[:10] or date.today().isoformat(),
                    pdf_url=ATTACH + att, kind=kind))
            total = ((data.get("Table1") or [{}])[0]).get("ROWCNT") or 0
            if page * 50 >= int(total):
                break
            page += 1
        return out

    async def close(self):
        await self.client.aclose()
