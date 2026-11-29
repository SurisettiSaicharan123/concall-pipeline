from __future__ import annotations

import json
from pathlib import Path

from fastapi import APIRouter, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, PlainTextResponse

from app import config

router = APIRouter()
STATIC = Path(__file__).parent / "static"


def _row(r):
    d = dict(r)
    d["sources"] = json.loads(d.get("sources") or "[]")
    return d


@router.get("/")
def index():
    return FileResponse(STATIC / "index.html")


@router.get("/api/filings")
def filings(request: Request, status: str | None = None):
    return [_row(r) for r in request.app.state.db.list(status)]


@router.get("/api/filings/{fid}")
def filing(fid: int, request: Request):
    r = request.app.state.db.get(fid)
    if not r:
        raise HTTPException(404)
    d = _row(r)
    d["summary"] = json.loads(d.pop("summary_json")) if d.get("summary_json") else None
    return d


@router.get("/api/filings/{fid}/summary.md", response_class=PlainTextResponse)
def markdown(fid: int, request: Request):
    r = request.app.state.db.get(fid)
    if not r or not r["summary_md"]:
        raise HTTPException(404)
    return r["summary_md"]


@router.get("/api/filings/{fid}/transcript.txt", response_class=PlainTextResponse)
def transcript(fid: int):
    p = config.TEXT_DIR / f"{fid}.txt"
    if not p.exists():
        raise HTTPException(404)
    return p.read_text(encoding="utf-8")


@router.post("/api/filings/{fid}/retry")
async def retry(fid: int, request: Request):
    db = request.app.state.db
    if not db.get(fid):
        raise HTTPException(404)
    db.update(fid, status="queued", attempts=0, error="")
    await request.app.state.queue.put(fid)
    return {"queued": fid}


@router.websocket("/ws")
async def ws(websocket: WebSocket, replay: int = 0):
    """Subscribe to live events. ?replay=N first sends the N most recent summaries."""
    hub, db = websocket.app.state.hub, websocket.app.state.db
    await hub.connect(websocket)
    try:
        await websocket.send_text(json.dumps({"type": "hello", "message": "subscribed"}))
        for r in reversed(db.recent_summaries(min(replay, 50))):
            await websocket.send_text(json.dumps({"type": "summary", "data": json.loads(r["summary_json"])}))
        while True:
            await websocket.receive_text()  # keep-alive; clients may send pings
    except WebSocketDisconnect:
        pass
    finally:
        hub.disconnect(websocket)
