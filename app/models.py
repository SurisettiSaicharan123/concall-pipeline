"""Shared data shapes: a discovered Filing and the final Summary schema."""
from __future__ import annotations

from dataclasses import dataclass

from pydantic import BaseModel, Field


@dataclass
class Filing:
    exchange: str            # "NSE" | "BSE"
    ext_id: str              # exchange's own id for the announcement
    company: str
    scrip_code: str          # BSE code ("" if unknown)
    nse_symbol: str          # NSE symbol ("" if unknown)
    subject: str
    filed_date: str          # YYYY-MM-DD
    pdf_url: str
    kind: str                # "transcript" | "audio"


class Item(BaseModel):
    text: str
    evidence: str = ""       # verbatim quote from the transcript backing `text`
    verified: bool = True    # evidence quote located in transcript


class Segment(BaseModel):
    segment: str
    notes: str
    evidence: str = ""
    verified: bool = True


class Metric(BaseModel):
    metric: str
    value: str
    context: str = ""
    evidence: str = ""
    verified: bool = True


class QA(BaseModel):
    question: str
    answer: str
    asked_by: str = ""
    evidence: str = ""
    verified: bool = True


class Tone(BaseModel):
    label: str = "neutral"   # positive | neutral | cautious | negative
    score: float = 0.0       # -1 .. 1
    rationale: str = ""


class Summary(BaseModel):
    company: str
    scrip_code: str = ""
    nse_symbol: str = ""
    quarter: str = ""
    call_date: str = ""
    source: str = ""
    source_url: str = ""
    source_urls: list[str] = Field(default_factory=list)
    tldr: list[str] = Field(default_factory=list)
    management_commentary: list[Item] = Field(default_factory=list)
    guidance: list[Item] = Field(default_factory=list)
    segment_performance: list[Segment] = Field(default_factory=list)
    key_metrics: list[Metric] = Field(default_factory=list)
    notable_qa: list[QA] = Field(default_factory=list)
    risks: list[Item] = Field(default_factory=list)
    tone: Tone = Field(default_factory=Tone)
    grounding: dict = Field(default_factory=dict)
    model: str = ""
    generated_at: str = ""
