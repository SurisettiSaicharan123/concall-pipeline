"""Split a transcript into model-sized excerpts on speaker-turn boundaries, with one turn of overlap."""
from __future__ import annotations

import re


def chunk_text(text: str, max_chars: int, overlap_chars: int = 1500) -> list[str]:
    paras: list[str] = []
    for p in text.split("\n\n"):
        while len(p) > max_chars:  # one monster paragraph: cut at a sentence boundary
            cut = p.rfind(". ", 0, max_chars)
            cut = cut + 1 if cut > max_chars // 2 else max_chars
            paras.append(p[:cut])
            p = p[cut:].lstrip()
        if p.strip():
            paras.append(p)
    chunks, cur, size = [], [], 0
    for p in paras:
        if cur and size + len(p) > max_chars:
            chunks.append("\n\n".join(cur))
            tail = cur[-1] if len(cur[-1]) <= overlap_chars else ""
            cur, size = ([tail] if tail else []), len(tail)
        cur.append(p)
        size += len(p) + 2
    if cur:
        chunks.append("\n\n".join(cur))
    return chunks
