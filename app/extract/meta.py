"""Derive quarter and call date from the transcript text / filing metadata."""
from __future__ import annotations

import re
from datetime import date, datetime

_Q = re.compile(r"\bQ\s*([1-4])\s*[-,]?\s*(?:FY|F\.Y\.?)\s*['\u2019]?\s*(?:20)?(\d{2})\b", re.I)
_Q2 = re.compile(r"\b(first|second|third|fourth)\s+quarter\b.{0,40}?(?:FY|financial year)\s*(?:20)?(\d{2})", re.I)
_D1 = re.compile(r"\b(\d{1,2})(?:st|nd|rd|th)?[\s,\-]+([A-Za-z]{3,9})[\s,.\-]+(20\d{2})\b")
_D2 = re.compile(r"\b([A-Za-z]{3,9})\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(20\d{2})\b")
_ORD = {"first": 1, "second": 2, "third": 3, "fourth": 4}
_QEND = {(3, 31), (6, 30), (9, 30), (12, 31)}


def _month(s: str) -> int | None:
    for fmt in ("%B", "%b"):
        try:
            return datetime.strptime(s[:9] if fmt == "%B" else s[:3], fmt).month
        except ValueError:
            pass
    return None








def find_call_date(text: str, fallback: str) -> str:
    head = text[:4000]
    cands = []
    for rx, dmy in ((_D1, True), (_D2, False)):
        for m in rx.finditer(head):
            d, mn, y = (m.group(1), m.group(2), m.group(3)) if dmy else (m.group(2), m.group(1), m.group(3))
            mo = _month(mn)
            if not mo:
                continue
            try:
                dt = date(int(y), mo, int(d))
            except ValueError:
                continue
            ctx = head[max(0, m.start() - 60):m.start()].lower()
            score = 0
            if re.search(r"(held on|call on|dated|date:|\bon)\s*$", ctx):
                score += 2
            if re.search(r"(ended|ending|as of|as at|as on)\s*$", ctx) or (dt.month, dt.day) in _QEND:
                score -= 3
            cands.append((score, m.start(), dt))
    good = [c for c in cands if c[0] >= 0]
    if not good:
        return fallback
    good.sort(key=lambda c: (-c[0], c[1]))
    return good[0][2].isoformat()






































def find_quarter(text: str, subject: str, call_date: str) -> str:
    for src in (subject, text[:4000]):
        m = _Q.search(src)
        if m:
            return f"Q{m.group(1)} FY{m.group(2)}"
        m = _Q2.search(src)
        if m:
            return f"Q{_ORD[m.group(1).lower()]} FY{m.group(2)}"
    try:  # infer from Indian fiscal calendar (Apr-Mar); calls happen after quarter end
        d = date.fromisoformat(call_date)
    except ValueError:
        return ""
    if d.month >= 7 and d.month <= 9:
        return f"Q1 FY{(d.year + 1) % 100:02d}"
    if d.month >= 10:
        return f"Q2 FY{(d.year + 1) % 100:02d}"
    if d.month <= 3:
        return f"Q3 FY{d.year % 100:02d}"
    return f"Q4 FY{d.year % 100:02d}"
