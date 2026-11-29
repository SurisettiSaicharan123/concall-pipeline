"""Process one filing end to end: download -> extract -> summarise -> persist -> broadcast."""
from __future__ import annotations

import asyncio
import json
import logging

from app import config
from app.db import DB
from app.extract.meta import find_call_date, find_quarter
from app.extract.pdf import extract_pdf
from app.serve.hub import Hub
from app.summarize.llm import LLM
from app.summarize.render import to_markdown
from app.summarize.summarizer import summarize
from app.watch.download import download_pdf

log = logging.getLogger("pipeline")


async def _status(db: DB, hub: Hub, fid: int, status: str, **extra):
    db.update(fid, status=status, **extra)
    await hub.broadcast({"type": "status", "id": fid, "status": status, "error": extra.get("error", "")})


async def process(fid: int, db: DB, hub: Hub, llm: LLM):
    row = db.get(fid)
    if not row or row["status"] == "done":
        return
    sources = json.loads(row["sources"])
    try:
        await _status(db, hub, fid, "downloading", attempts=row["attempts"] + 1, error="")
        path, sha = None, None
        errs = []
        for s in sources:  # try each exchange's copy until one downloads
            try:
                path, sha = await download_pdf(s["url"])
                src = s
                break
            except Exception as e:
                errs.append(f"{s['exchange']}: {e}")
        if not path:
            raise RuntimeError("; ".join(errs))
        dup = db.find_by_sha(sha, fid)
        if dup:
            await _status(db, hub, fid, "duplicate", pdf_sha=sha)
            return
        db.update(fid, pdf_sha=sha)

        await _status(db, hub, fid, "extracting")
        ex = await asyncio.to_thread(extract_pdf, path)
        if len(ex.text) < config.MIN_TRANSCRIPT_CHARS:
            raise RuntimeError(f"too little text extracted ({len(ex.text)} chars, {ex.pages} pages) — "
                               "scanned PDF without OCR, or not a transcript")
        (config.TEXT_DIR / f"{fid}.txt").write_text(ex.text, encoding="utf-8")

        call_date = find_call_date(ex.text, row["filed_date"])
        quarter = find_quarter(ex.text, row["subject"], call_date)
        meta = dict(company=row["company"], scrip_code=row["scrip_code"], nse_symbol=row["nse_symbol"],
                    quarter=quarter, call_date=call_date, source=src["exchange"], source_url=src["url"],
                    source_urls=[s["url"] for s in sources])
        db.update(fid, quarter=quarter, call_date=call_date)

        await _status(db, hub, fid, "summarizing")
        summary = await summarize(ex.text, meta, llm)
        payload = {"id": fid, **summary.model_dump()}
        db.update(fid, summary_json=json.dumps(payload, ensure_ascii=False), summary_md=to_markdown(summary))
        await _status(db, hub, fid, "done")
        await hub.broadcast({"type": "summary", "data": payload})
        log.info("done: %s %s", row["company"], quarter)
    except Exception as e:
        log.exception("filing %s failed", fid)
        await _status(db, hub, fid, "failed", error=str(e)[:500])
