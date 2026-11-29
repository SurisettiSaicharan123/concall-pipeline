"""Map-reduce summarisation: extract per chunk (with evidence quotes) -> merge -> final JSON -> grounding check."""
from __future__ import annotations

import asyncio
import json
import logging
from datetime import datetime, timezone

from app import config
from app.models import QA, Item, Metric, Segment, Summary, Tone
from app.summarize.chunk import chunk_text
from app.summarize.llm import LLM
from app.summarize.prompts import MAP_PROMPT, MAP_SYSTEM, REDUCE_PROMPT, REDUCE_SYSTEM
from app.summarize.verify import norm, verify

log = logging.getLogger("summarize")
CAPS = {"management_commentary": 40, "guidance": 40, "segments": 40, "metrics": 60, "qa": 30, "risks": 40, "tone": 12}


def merge_partials(partials: list[dict]) -> dict:
    """Concatenate per-chunk extractions, de-duplicate on evidence quote, cap list sizes so the reduce fits."""
    merged: dict[str, list] = {k: [] for k in CAPS}
    seen: dict[str, set] = {k: set() for k in CAPS}
    for p in partials:
        for k in CAPS:
            for it in (p.get(k) or []):
                if not isinstance(it, dict):
                    continue
                key = norm(str(it.get("evidence", "")))[:120] or norm(json.dumps(it))[:120]
                if key in seen[k]:
                    continue
                seen[k].add(key)
                merged[k].append(it)
    return {k: v[:CAPS[k]] for k, v in merged.items()}


def _items(lst) -> list[Item]:
    out = []
    for x in lst or []:
        if isinstance(x, str):
            out.append(Item(text=x))
        elif isinstance(x, dict) and x.get("text"):
            out.append(Item(text=str(x["text"]), evidence=str(x.get("evidence", ""))))
    return out


def build_summary(final: dict, meta: dict) -> Summary:
    tone = final.get("tone") or {}
    if not isinstance(tone, dict):
        tone = {}
    try:
        score = max(-1.0, min(1.0, float(tone.get("score", 0))))
    except (TypeError, ValueError):
        score = 0.0
    g = lambda d, *ks: {k: str(d.get(k, "")) for k in ks}
    return Summary(
        **meta,
        tldr=[str(x) for x in (final.get("tldr") or [])][:5],
        management_commentary=_items(final.get("management_commentary")),
        guidance=_items(final.get("guidance")),
        risks=_items(final.get("risks")),
        segment_performance=[Segment(**g(x, "segment", "notes", "evidence")) for x in final.get("segment_performance") or []
                             if isinstance(x, dict) and x.get("segment")],
        key_metrics=[Metric(**g(x, "metric", "value", "context", "evidence")) for x in final.get("key_metrics") or []
                     if isinstance(x, dict) and x.get("metric") and x.get("value")],
        notable_qa=[QA(**g(x, "question", "answer", "asked_by", "evidence")) for x in final.get("notable_qa") or []
                    if isinstance(x, dict) and x.get("question") and x.get("answer")],
        tone=Tone(label=str(tone.get("label", "neutral")), score=score, rationale=str(tone.get("rationale", ""))),
    )


async def summarize(text: str, meta: dict, llm: LLM) -> Summary:
    chunks = chunk_text(text, config.CHUNK_CHARS)
    log.info("%s: %d chars -> %d chunks", meta["company"], len(text), len(chunks))

    async def run(i: int, c: str):
        try:
            return await llm.json(MAP_SYSTEM, MAP_PROMPT.format(company=meta["company"], i=i + 1, n=len(chunks), chunk=c))
        except Exception as e:  # one bad chunk must not sink the whole transcript
            log.error("map chunk %d failed: %s", i + 1, e)
            return None

    results = await asyncio.gather(*(run(i, c) for i, c in enumerate(chunks)))
    partials = [r for r in results if r]
    if not partials:
        raise RuntimeError("all chunks failed in the map step")
    merged = merge_partials(partials)
    final = await llm.json(REDUCE_SYSTEM, REDUCE_PROMPT.format(
        company=meta["company"], quarter=meta["quarter"], call_date=meta["call_date"],
        partials=json.dumps(merged, ensure_ascii=False)))
    summary = build_summary(final, meta)
    summary = verify(summary, text, config.STRICT_GROUNDING)
    summary.grounding.update(chunks=len(chunks), chunks_failed=len(chunks) - len(partials))
    summary.model = llm.model
    summary.generated_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    return summary
