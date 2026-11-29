from pydantic import BaseModel, Field


class Point(BaseModel):
    text: str
    evidence: str = ""          # verbatim quote from the transcript


class Segment(BaseModel):
    segment: str
    notes: str
    evidence: str = ""


class Metric(BaseModel):
    metric: str
    value: str
    context: str = ""
    evidence: str = ""


class QA(BaseModel):
    question: str
    answer: str
    asked_by: str = ""
    evidence: str = ""


class Tone(BaseModel):
    label: str = "neutral"      # positive | neutral | cautious | negative
    rationale: str = ""


class Summary(BaseModel):
    company: str
    scrip_code: str
    nse_symbol: str
    quarter: str
    call_date: str
    source: str
    source_url: str
    tldr: list[str] = Field(default_factory=list)
    management_commentary: list[Point] = Field(default_factory=list)
    guidance: list[Point] = Field(default_factory=list)
    segment_performance: list[Segment] = Field(default_factory=list)
    key_metrics: list[Metric] = Field(default_factory=list)
    notable_qa: list[QA] = Field(default_factory=list)
    risks: list[Point] = Field(default_factory=list)
    tone: Tone = Field(default_factory=Tone)
    quality: dict = Field(default_factory=dict)   # grounding stats: kept/dropped items, chunks
