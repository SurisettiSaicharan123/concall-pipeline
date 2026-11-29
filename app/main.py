"""Single process: watcher + workers + REST + WebSocket + UI."""
from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app import config
from app.db import DB
from app.pipeline import process
from app.serve.api import router
from app.serve.hub import Hub
from app.summarize.llm import LLM
from app.watch.watcher import watch_forever

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")


async def worker(app: FastAPI):
    while True:
        fid = await app.state.queue.get()
        try:
            await process(fid, app.state.db, app.state.hub, app.state.llm)
        finally:
            app.state.queue.task_done()


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.db, app.state.hub, app.state.llm = DB(config.DB_PATH), Hub(), LLM()
    app.state.queue = asyncio.Queue()
    for fid in app.state.db.pending_ids(config.MAX_ATTEMPTS):  # resume after restart
        app.state.queue.put_nowait(fid)
    tasks = [asyncio.create_task(worker(app)) for _ in range(config.WORKERS)]
    tasks.append(asyncio.create_task(watch_forever(app.state.db, app.state.hub, app.state.queue)))
    yield
    for t in tasks:
        t.cancel()


app = FastAPI(title="Concall Pipeline", lifespan=lifespan)
app.include_router(router)
