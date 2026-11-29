import asyncio, sys
from datetime import date, timedelta
sys.path.insert(0, ".")
from app.watch.nse import NSEClient, BASE
from app.watch.bse import BSEClient, API
from app.watch.filters import classify

async def main():
    days = int(sys.argv[1]) if len(sys.argv) > 1 else 7
    end = date.today(); start = end - timedelta(days=days)

    nse = NSEClient(); await nse._warm()
    r = await nse.client.get(f"{BASE}/api/corporate-announcements", params={
        "index": "equities", "from_date": start.strftime("%d-%m-%Y"), "to_date": end.strftime("%d-%m-%Y")})
    data = r.json(); rows = data.get("data", []) if isinstance(data, dict) else data
    print("NSE rows:", len(rows))
    if rows: print("NSE keys:", list(rows[0].keys()))
    hits = [x for x in rows if classify(" | ".join(str(x.get(k) or "") for k in ("desc", "attchmntText")))]
    print("NSE classified as concall:", len(hits))
    for x in hits[:5]: print("  ", x.get("sm_name"), "|", x.get("desc"), "|", x.get("attchmntFile"))

    bse = BSEClient()
    r = await bse.client.get(API, params={"pageno": 1, "strCat": "-1", "strPrevDate": start.strftime("%Y%m%d"),
        "strScrip": "", "strSearch": "P", "strToDate": end.strftime("%Y%m%d"), "strType": "C", "subcategory": "-1"})
    d = r.json(); rows = d.get("Table") or []
    print("BSE rows (page 1):", len(rows), "| total:", (d.get("Table1") or [{}])[0].get("ROWCNT"))
    if rows: print("BSE keys:", list(rows[0].keys()))
    hits = [x for x in rows if classify(" | ".join(str(x.get(k) or "") for k in ("NEWSSUB", "HEADLINE", "SUBCATNAME", "CATEGORYNAME")))]
    print("BSE classified as concall (page 1):", len(hits))
    for x in hits[:5]: print("  ", x.get("SLONGNAME"), "|", x.get("NEWSSUB"), "|", x.get("ATTACHMENTNAME"))

asyncio.run(main())