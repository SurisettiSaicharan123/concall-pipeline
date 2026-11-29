import asyncio, sys
from datetime import date, timedelta
import httpx
sys.path.insert(0, ".")
from app.http import browser_headers

END = date.today(); START = END - timedelta(days=3)
P = {"pageno": 1, "strCat": "-1", "strPrevDate": START.strftime("%Y%m%d"), "strScrip": "",
     "strSearch": "P", "strToDate": END.strftime("%Y%m%d"), "strType": "C", "subcategory": "-1"}

async def main():
    tests = [
        ("api.bseindia.com AnnSubCategoryGetData", "https://api.bseindia.com/BseIndiaAPI/api/AnnSubCategoryGetData/w", True),
        ("api.bseindia.com AnnGetData", "https://api.bseindia.com/BseIndiaAPI/api/AnnGetData/w", True),
        ("api.bseindia.in AnnSubCategoryGetData", "https://api.bseindia.in/BseIndiaAPI/api/AnnSubCategoryGetData/w", True),
        ("no warm-up, same endpoint", "https://api.bseindia.com/BseIndiaAPI/api/AnnSubCategoryGetData/w", False),
    ]
    for label, url, warm in tests:
        try:
            async with httpx.AsyncClient(headers=browser_headers("https://www.bseindia.com/", "https://www.bseindia.com"),
                                         timeout=30, follow_redirects=True) as c:
                if warm:
                    await c.get("https://www.bseindia.com/")
                    await c.get("https://www.bseindia.com/corporates/ann.html")
                r = await c.get(url, params=P)
                print(f"\n[{label}] {r.status_code} len={len(r.text)} cookies={list(c.cookies.keys())}")
                print(r.text[:300])
        except Exception as e:
            print(f"\n[{label}] ERROR {e!r}")

asyncio.run(main())