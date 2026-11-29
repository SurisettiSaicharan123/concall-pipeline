"""Grounding check: every evidence quote must (approximately) appear in the transcript and every
number in a metric value must appear in the transcript. Ungrounded items are dropped (strict) or flagged."""
from __future__ import annotations

import re

from app.models import Summary

_NUM = re.compile(r"\d[\d,]*\.?\d*")
_ELLIPSIS = re.compile(r"\.{2,}|\u2026")


def norm(s: str) -> str:
    s = s.lower().replace("\u2019", "'").replace("\u2018", "'")
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9%]+", " ", s)).strip()


class Grounder:
    def __init__(self, transcript: str):
        self.text = norm(transcript)
        toks = self.text.split()
        self.grams = {" ".join(toks[i:i + 4]) for i in range(max(len(toks) - 3, 0))}
        self.nums = {n.replace(",", "").rstrip(".") for n in _NUM.findall(transcript)}

    def quote_ok(self, quote: str) -> bool:
        """Evidence may join fragments with '...'; every fragment must be found on its own."""
        parts = [p for p in _ELLIPSIS.split(quote) if len(norm(p).split()) >= 3]
        return bool(parts) and all(self._part_ok(p) for p in parts)

    def _part_ok(self, quote: str) -> bool:
        q = norm(quote)
        if len(q) < 8:
            return False
        if q in self.text:
            return True
        toks = q.split()
        if len(toks) < 4:
            return False
        g = [" ".join(toks[i:i + 4]) for i in range(len(toks) - 3)]
        return sum(1 for x in g if x in self.grams) / len(g) >= 0.8  # tolerate OCR / whitespace noise

    def numbers_ok(self, value: str) -> bool:
        nums = {n.replace(",", "").rstrip(".") for n in _NUM.findall(value)}
        return all(n in self.nums for n in nums)

    def unsupported_numbers(self, line: str) -> list[str]:
        return sorted(n for n in {x.replace(",", "").rstrip(".") for x in _NUM.findall(line)} if n not in self.nums)


def verify(summary: Summary, transcript: str, strict: bool) -> Summary:
    g = Grounder(transcript)
    stats = {"checked": 0, "dropped": 0, "flagged": 0}

    def check(items, ok_fn):
        kept = []
        for it in items:
            stats["checked"] += 1
            ok = ok_fn(it)
            it.verified = ok
            if ok:
                kept.append(it)
            elif strict:
                stats["dropped"] += 1
            else:
                stats["flagged"] += 1
                kept.append(it)
        return kept

    q = lambda it: g.quote_ok(it.evidence)
    summary.management_commentary = check(summary.management_commentary, q)
    summary.guidance = check(summary.guidance, q)
    summary.risks = check(summary.risks, q)
    summary.segment_performance = check(summary.segment_performance, q)
    summary.notable_qa = check(summary.notable_qa, q)
    summary.key_metrics = check(summary.key_metrics, lambda it: g.quote_ok(it.evidence) and g.numbers_ok(it.value))
    bad = {t: g.unsupported_numbers(t) for t in summary.tldr}
    summary.grounding = {**stats, "tldr_unsupported_numbers": {t: n for t, n in bad.items() if n}}
    if strict:  # remove tldr lines carrying numbers that never appear in the call
        summary.tldr = [t for t in summary.tldr if not bad[t]]
    return summary
