from __future__ import annotations

from app.models import Summary


def to_markdown(s: Summary) -> str:
    L = [f"# {s.company} — {s.quarter or 'Earnings call'}", ""]
    meta = [f"**Call date:** {s.call_date}", f"**Source:** {s.source}"]
    if s.nse_symbol:
        meta.append(f"**NSE:** {s.nse_symbol}")
    if s.scrip_code:
        meta.append(f"**BSE:** {s.scrip_code}")
    L += [" · ".join(meta), ""]
    L += ["## TL;DR"] + [f"- {t}" for t in s.tldr] + [""]
    L += [f"**Management tone:** {s.tone.label} ({s.tone.score:+.1f}) — {s.tone.rationale}", ""]

    def bullets(title, items):
        if items:
            L.extend([f"## {title}"] + [f"- {i.text}" for i in items] + [""])

    bullets("Management commentary", s.management_commentary)
    bullets("Guidance / outlook", s.guidance)
    if s.segment_performance:
        L += ["## Segment performance"] + [f"- **{x.segment}:** {x.notes}" for x in s.segment_performance] + [""]
    if s.key_metrics:
        L += ["## Key numbers", "| Metric | Value | Context |", "|---|---|---|"]
        L += [f"| {m.metric} | {m.value} | {m.context} |" for m in s.key_metrics] + [""]
    if s.notable_qa:
        L += ["## Notable Q&A"]
        for q in s.notable_qa:
            L += [f"**Q{' (' + q.asked_by + ')' if q.asked_by else ''}:** {q.question}", f"**A:** {q.answer}", ""]
    bullets("Risks / concerns", s.risks)
    g = s.grounding
    L += ["---", f"_Grounding: {g.get('checked', 0)} items checked, {g.get('dropped', 0)} dropped, "
          f"{g.get('flagged', 0)} flagged. Model: {s.model}. Generated {s.generated_at}._"]
    return "\n".join(L)
