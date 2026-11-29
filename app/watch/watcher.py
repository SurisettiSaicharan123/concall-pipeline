"""Polling loop: NSE + BSE -> classify -> watchlist -> dedupe -> enqueue. Each exchange fails independently."""
from __future__ import annotations

import asyncio
import logging
from datetime import date, timedelta

from app import config
from app.db import DB
from app.models import Filing
from app.serve.hub import Hub
from app.watch.bse import BSEClient
from app.watch.filters import is_watched
from app.watch.nse import NSEClient

log = logging.getLogger("watcher")


async def ingest(filings: list[Filing], db: DB, hub: Hub, queue: asyncio.Queue) -> int:
    new = 0
    for f in filings:
        if not is_watched(f, config.WATCHLIST):
            continue
        fid, is_new = db.register(f)
        if is_new:
            new += 1
            log.info("new %s filing: %s [%s] (%s)", f.kind, f.company, f.exchange, f.filed_date)
            await hub.broadcast({"type": "status", "id": fid, "status": "queued" if f.kind == "transcript" else "awaiting_transcript"})
            if f.kind == "transcript":
                await queue.put(fid)
    return new


async def watch_forever(db: DB, hub: Hub, queue: asyncio.Queue):
    nse, bse = NSEClient(), BSEClient()
    try:
        while True:
            end = date.today()
            start = end - timedelta(days=config.LOOKBACK_DAYS)
            for name, fetch in (("NSE", lambda: nse.announcements(start, end)), ("BSE", lambda: bse.announcements(start, end))):
                try:
                    n = await ingest(await fetch(), db, hub, queue)
                    log.info("%s poll ok, %d new", name, n)
                except Exception as e:
                    log.error("%s poll failed: %s", name, e)
            for fid in db.pending_ids(config.MAX_ATTEMPTS):  # retry failures / resume interrupted work
                row = db.get(fid)
                if row["status"] == "failed":
                    await queue.put(fid)
            await asyncio.sleep(config.POLL_INTERVAL)
    finally:
        await nse.close()
        await bse.close()
