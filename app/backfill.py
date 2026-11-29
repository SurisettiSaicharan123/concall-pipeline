"""On-demand historical pull:  python -m app.backfill --days 120 [--company infosys] [--process]

Queues historical concall filings (30-day windows) for the watchlist or one company.
With --process it also runs the full pipeline inline and prints results."""
from __future__ import annotations

import argparse
import asyncio
import logging
from datetime import date, timedelta

from app import config
from app.db import DB
from app.pipeline import process
from app.serve.hub import Hub
from app.summarize.llm import LLM
from app.watch.bse import BSEClient
from app.watch.filters import is_watched
from app.watch.nse import NSEClient


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=120)
    ap.add_argument("--company", default="", help="name fragment / NSE symbol / BSE code; default = WATCHLIST")
    ap.add_argument("--process", action="store_true")
    a = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    wl = [a.company] if a.company else config.WATCHLIST
    db, hub, llm = DB(config.DB_PATH), Hub(), LLM()
    nse, bse = NSEClient(), BSEClient()
    ids, end = [], date.today()
    try:
        for off in range(0, a.days, 30):
            e, s = end - timedelta(days=off), end - timedelta(days=min(off + 30, a.days))
            for name, fetch in (("NSE", nse.announcements), ("BSE", bse.announcements)):
                try:
                    for f in await fetch(s, e):
                        if is_watched(f, wl):
                            fid, new = db.register(f)
                            if new and f.kind == "transcript":
                                ids.append(fid)
                except Exception as ex:
                    logging.error("%s window %s..%s failed: %s", name, s, e, ex)
        print(f"queued {len(ids)} new transcript filings")
        if a.process:
            for fid in sorted(set(ids) | set(db.pending_ids(config.MAX_ATTEMPTS))):
                await process(fid, db, hub, llm)
    finally:
        await nse.close()
        await bse.close()


if __name__ == "__main__":
    asyncio.run(main())
