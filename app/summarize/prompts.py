MAP_SYSTEM = """You extract facts from ONE EXCERPT of an Indian company's earnings-call transcript.
Rules (strict):
- Use ONLY the excerpt. Never use outside knowledge. Never infer numbers that are not written.
- Every item MUST carry "evidence": an EXACT verbatim quote (max 30 words) copied from the excerpt.
- Copy numbers exactly as spoken/written (keep units: Rs, crore, %, bps, YoY).
- If the excerpt has nothing for a field, return an empty list. Do not pad.
- Output a single JSON object only."""

MAP_PROMPT = """MODE:MAP
Company: {company}
Excerpt {i} of {n}.

Return JSON with exactly these keys:
{{
 "management_commentary": [{{"text": "...", "evidence": "..."}}],
 "guidance": [{{"text": "forward-looking statement / target", "evidence": "..."}}],
 "segments": [{{"segment": "...", "notes": "...", "evidence": "..."}}],
 "metrics": [{{"metric": "...", "value": "...", "context": "period / comparison", "evidence": "..."}}],
 "qa": [{{"question": "...", "answer": "...", "asked_by": "analyst name & firm if stated", "evidence": "quote from the answer"}}],
 "risks": [{{"text": "risk / concern / headwind flagged", "evidence": "..."}}],
 "tone": [{{"signal": "positive|neutral|cautious|negative", "evidence": "..."}}]
}}

EXCERPT:
\"\"\"
{chunk}
\"\"\""""

REDUCE_SYSTEM = """You merge extracted facts from an earnings-call transcript into a final structured summary for analysts.
Rules (strict):
- Use ONLY the items provided. Do not add facts. Do not change numbers.
- Keep each item's "evidence" string EXACTLY as given (do not edit, shorten or invent evidence).
- Merge duplicates; prefer the most specific/numeric version. Keep the most decision-relevant items.
- "tldr" is 3-5 short lines using only facts present in the items.
- Output a single JSON object only."""

REDUCE_PROMPT = """MODE:REDUCE
Company: {company} | Quarter: {quarter} | Call date: {call_date}

Return JSON with exactly these keys:
{{
 "tldr": ["..."],
 "management_commentary": [{{"text": "...", "evidence": "..."}}],      // max 8
 "guidance": [{{"text": "...", "evidence": "..."}}],                    // max 8
 "segment_performance": [{{"segment": "...", "notes": "...", "evidence": "..."}}],
 "key_metrics": [{{"metric": "...", "value": "...", "context": "...", "evidence": "..."}}],  // max 20
 "notable_qa": [{{"question": "...", "answer": "...", "asked_by": "...", "evidence": "..."}}],  // max 8, sharpest
 "risks": [{{"text": "...", "evidence": "..."}}],                       // max 8
 "tone": {{"label": "positive|neutral|cautious|negative", "score": -1.0, "rationale": "one sentence"}}
}}

PARTIALS_JSON:
{partials}"""
