"""Offline stand-in for an LLM so the whole pipeline can be exercised without an API key.
MAP: returns canned items whose evidence quotes exist in samples/demo_transcript.txt. REDUCE: echoes the partials."""
import json
import re

CANNED = {
    "management_commentary": [{"text": "Management described a strong quarter led by the Industrial segment.",
                               "evidence": "We delivered a strong quarter, led by our Industrial segment"}],
    "guidance": [{"text": "Targets 14-16% revenue growth for FY27.",
                  "evidence": "we expect revenue growth of 14 to 16 percent in FY27"}],
    "segments": [{"segment": "Industrial", "notes": "Revenue grew 18% year on year.",
                  "evidence": "Industrial segment revenue grew 18 percent year on year"}],
    "metrics": [{"metric": "Order book", "value": "Rs 4,200 crore", "context": "end of quarter",
                 "evidence": "our order book stands at Rs 4,200 crore"}],
    "qa": [{"question": "What is driving the margin expansion?", "answer": "Operating leverage and a better product mix.",
            "asked_by": "Analyst (Demo Securities)", "evidence": "driven by operating leverage and a better product mix"}],
    "risks": [{"text": "Commodity price volatility could pressure margins.",
               "evidence": "commodity price volatility remains a risk to margins"}],
    "tone": [{"signal": "positive", "evidence": "We delivered a strong quarter"}],
}


def mock_complete(prompt: str) -> str:
    if "MODE:REDUCE" in prompt:
        p = json.loads(prompt.split("PARTIALS_JSON:", 1)[1].strip())
        return json.dumps({
            "tldr": ["Strong quarter led by the Industrial segment.", "Order book at Rs 4,200 crore.",
                     "FY27 revenue growth guided at 14-16%."],
            "management_commentary": p.get("management_commentary", []), "guidance": p.get("guidance", []),
            "segment_performance": p.get("segments", []), "key_metrics": p.get("metrics", []),
            "notable_qa": p.get("qa", []), "risks": p.get("risks", []),
            "tone": {"label": "positive", "score": 0.6, "rationale": "Confident language on growth and margins."}})
    excerpt = prompt.split("EXCERPT:", 1)[1]
    has = "order book stands at Rs 4,200 crore" in re.sub(r"\s+", " ", excerpt)
    return json.dumps(CANNED if has else {k: [] for k in CANNED})
