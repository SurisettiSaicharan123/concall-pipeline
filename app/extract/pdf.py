"""PDF -> clean transcript text.

Handles: two-column pages, repeated headers/footers, page numbers, hyphenated line breaks,
speaker labels (each speaker turn becomes its own paragraph), and an optional OCR fallback.
"""
from __future__ import annotations

import logging
import re
from collections import Counter
from dataclasses import dataclass

try:
    import pymupdf as fitz  # PyMuPDF >= 1.24.3
except ImportError:  # older releases
    import fitz

log = logging.getLogger("extract")

PAGE_NUM = re.compile(r"^\s*(page\s*)?\d{1,3}(\s*(of|/)\s*\d{1,3})?\s*$", re.I)
SPEAKER = re.compile(r"^(?P<who>[A-Z][A-Za-z.'\-]*(?:[\s,/&()\-\u2013]+[A-Za-z.'\-&()]+){0,7})\s*:\s*(?P<rest>.*)$")
NOT_SPEAKER = {"note", "source", "disclaimer", "date", "time", "venue", "subject", "ref", "regd", "tel", "email",
               "website", "cin", "phone", "fax", "dear sir", "sub", "scrip code", "symbol", "page"}


@dataclass
class Extracted:
    text: str
    pages: int
    ocr_pages: int


def extract_pdf(path: str) -> Extracted:
    doc = fitz.open(path)
    if doc.needs_pass:
        raise ValueError("PDF is password protected")
    pages_lines: list[list[str]] = []
    ocr_pages = 0
    for page in doc:
        lines = _page_lines(page)
        if sum(len(l) for l in lines) < 40:  # likely a scanned image
            ocr = _ocr_page(page)
            if ocr:
                lines, ocr_pages = ocr, ocr_pages + 1
        pages_lines.append(lines)
    pages_lines = _strip_repeated(pages_lines)
    text = _rebuild(pages_lines)
    return Extracted(text=text, pages=len(pages_lines), ocr_pages=ocr_pages)


def _page_lines(page) -> list[str]:
    blocks = [b for b in page.get_text("blocks") if b[6] == 0 and b[4].strip()]
    if not blocks:
        return []
    w = page.rect.width
    mid = w / 2
    spanning = [b for b in blocks if b[0] < mid - 0.08 * w and b[2] > mid + 0.08 * w]
    span_ids = {id(b) for b in spanning}
    left = [b for b in blocks if id(b) not in span_ids and (b[0] + b[2]) / 2 < mid]
    right = [b for b in blocks if id(b) not in span_ids and (b[0] + b[2]) / 2 >= mid]
    if len(left) >= 4 and len(right) >= 4 and len(spanning) <= 0.25 * len(blocks):
        top = min(b[1] for b in left + right)
        head = sorted([b for b in spanning if b[1] < top], key=lambda b: b[1])
        tail = sorted([b for b in spanning if b[1] >= top], key=lambda b: b[1])
        ordered = head + sorted(left, key=lambda b: b[1]) + sorted(right, key=lambda b: b[1]) + tail
    else:
        ordered = sorted(blocks, key=lambda b: (round(b[1]), b[0]))
    lines: list[str] = []
    for b in ordered:
        lines.extend(l.strip() for l in b[4].split("\n"))
        lines.append("")  # paragraph break between blocks
    return lines


def _ocr_page(page) -> list[str] | None:
    try:
        import pytesseract
        from PIL import Image
    except ImportError:
        log.warning("scanned page found but pytesseract/Pillow not installed; skipping OCR")
        return None
    try:
        pix = page.get_pixmap(dpi=200)
        img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
        return pytesseract.image_to_string(img).split("\n")
    except Exception as e:  # tesseract binary missing, etc.
        log.warning("OCR failed: %s", e)
        return None


def _key(line: str) -> str:
    return re.sub(r"\d+", "#", line.strip().lower())


def _strip_repeated(pages: list[list[str]]) -> list[list[str]]:
    """Drop lines repeated across many pages (headers/footers) and bare page numbers."""
    n = len(pages)
    counts: Counter = Counter()
    for lines in pages:
        nonempty = [l for l in lines if l.strip()]
        edge = set(_key(l) for l in nonempty[:3] + nonempty[-3:])
        counts.update(edge)
    threshold = max(3, int(0.4 * n))
    repeated = {k for k, c in counts.items() if c >= threshold and len(k) < 140} if n >= 3 else set()
    out = []
    for lines in pages:
        out.append([l for l in lines if not PAGE_NUM.match(l)
                    and (not l.strip() or _key(l) not in repeated or (_is_speaker(l) and len(l) < 60))])
    return out


def _is_speaker(line: str):
    m = SPEAKER.match(line)
    if m and m.group("who").lower() not in NOT_SPEAKER and len(m.group("who")) <= 60:
        return m
    return None


def _rebuild(pages: list[list[str]]) -> str:
    paras: list[str] = []
    buf: list[str] = []

    def flush():
        if buf:
            paras.append(re.sub(r"\s+", " ", " ".join(buf)).strip())
            buf.clear()

    for lines in pages:
        for line in lines:
            if not line.strip():
                continue  # block gaps: keep joining; only speaker changes split turns
            m = _is_speaker(line)
            if m:
                flush()
                buf.append(f"{m.group('who')}: {m.group('rest')}".strip())
                continue
            if buf and buf[-1].endswith("-") and line[:1].islower():
                buf[-1] = buf[-1][:-1] + line  # de-hyphenate
            else:
                buf.append(line)
    flush()
    return "\n\n".join(p for p in paras if p)
