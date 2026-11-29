import asyncio, sys
from collections import Counter
from datetime import date, timedelta
sys.path.insert(0, ".")
from app import config
from app.watch.nse import NSEClient
from app.watch.bse import BSEClient, API
from app.watch.filters import is_watched

async def main():
    end = date.today(); start = end - timedelta(days=30)

    nse = NSEClient()
    fl = await nse.announcements(start, end)
    print("NSE kinds:", Counter(f.kind for f in fl))
    w = [f for f in fl if is_watched(f, config.WATCHLIST)]
    print("NSE matching WATCHLIST:", len(w), Counter(f.kind for f in w))
    for f in w[:8]:
        print("  ", f.kind, f.company, f.filed_date, f.pdf_url)

    bse = BSEClient()
    variants = [
        ("1 day, strSearch=P", 1, "P"),
        ("1 day, strSearch=''", 1, ""),
        ("7 days, strSearch=P", 7, "P"),
    ]
    for label, days, srch in variants:
        s = end - timedelta(days=days)
        r = await bse.client.get(API, params={"pageno": 1, "strCat": "-1", "strPrevDate": s.strftime("%Y%m%d"),
            "strScrip": "", "strSearch": srch, "strToDate": end.strftime("%Y%m%d"), "strType": "C", "subcategory": "-1"})
        print(f"\nBSE [{label}] status={r.status_code} type={r.headers.get('content-type')} len={len(r.text)}")
        print(r.text[:400])

asyncio.run(main())