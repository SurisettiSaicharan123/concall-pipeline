"""Decide whether an announcement is a concall transcript, and whether we care about the company."""
from __future__ import annotations

import re

from app.models import Filing

_TRANSCRIPT = re.compile(r"transcript", re.I)
_CALL = re.compile(r"(earnings|conference|con[\s-]?call|analyst|investor|institutional|q[1-4]\s*fy)", re.I)
_AUDIO = re.compile(r"(audio|recording)", re.I)
_NOT_CALL = re.compile(r"(annual general meeting|\bagm\b|postal ballot|\begm\b|extra.?ordinary)", re.I)
_EARNINGS = re.compile(r"(earnings|analyst|conference call|con[\s-]?call|q[1-4]\s*fy)", re.I)
_SUFFIX = re.compile(r"\b(limited|ltd|pvt|private|the|inc|corporation|corp)\b")


def classify(text: str) -> str | None:
    """'transcript' | 'audio' | None. Audio-only filings are tracked but not processed."""
    if not _CALL.search(text):
        return None
    if _NOT_CALL.search(text) and not _EARNINGS.search(text):
        return None  # AGM / postal-ballot style filings
    if _TRANSCRIPT.search(text):
        return "transcript"
    if _AUDIO.search(text):
        return "audio"
    return None


def norm_name(name: str) -> str:
    n = re.sub(r"[^a-z0-9]+", " ", name.lower())
    n = _SUFFIX.sub(" ", n)
    return re.sub(r"\s+", " ", n).strip()


def is_watched(f: Filing, watchlist: list[str]) -> bool:
    if not watchlist:
        return True
    name = norm_name(f.company)
    for w in watchlist:
        wn = norm_name(w)
        if w.isdigit() and w == f.scrip_code:
            return True
        if f.nse_symbol and w.upper() == f.nse_symbol.upper():
            return True
        if wn and wn in name:
            return True
    return False
