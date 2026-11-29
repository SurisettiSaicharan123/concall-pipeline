import asyncio
import json
import os

os.environ["LLM_PROVIDER"] = "mock"
os.environ["LLM_MIN_INTERVAL"] = "0"
os.environ["DATA_DIR"] = "/tmp/concall_test_data"
os.environ["MIN_TRANSCRIPT_CHARS"] = "500"

from app.extract.meta import find_call_date, find_quarter  # noqa: E402
from app.extract.pdf import extract_pdf  # noqa: E402
from app.models import Filing, Summary  # noqa: E402
from app.summarize.chunk import chunk_text  # noqa: E402
from app.summarize.verify import Grounder, verify  # noqa: E402
from app.watch.filters import classify, is_watched, norm_name  # noqa: E402


def test_classify():
    assert classify("Transcript of Earnings Conference Call for Q1 FY26") == "transcript"
    assert classify("Audio recording of the analyst/investor conference call") == "audio"
    assert classify("Transcript of the 40th Annual General Meeting") is None
    assert classify("Board meeting outcome") is None


def test_watchlist_and_names():
    f = Filing("BSE", "1", "Infosys Ltd.", "500209", "", "x", "2026-07-24", "u", "transcript")
    assert norm_name("Infosys Limited") == norm_name("INFOSYS LTD.") == "infosys"
    assert is_watched(f, ["infosys"]) and is_watched(f, ["500209"]) and not is_watched(f, ["tcs"]) and is_watched(f, [])


def test_dedupe_across_exchanges(tmp_path):
    from app.db import DB
    db = DB(tmp_path / "t.db")
    a = Filing("NSE", "9", "Infosys Limited", "", "INFY", "t", "2026-07-24", "https://nse/x.pdf", "transcript")
    b = Filing("BSE", "7", "Infosys Ltd.", "500209", "", "t", "2026-07-24", "https://bse/x.pdf", "transcript")
    i1, n1 = db.register(a)
    i2, n2 = db.register(b)
    assert i1 == i2 and n1 and not n2
    row = db.get(i1)
    assert len(json.loads(row["sources"])) == 2 and row["scrip_code"] == "500209" and row["nse_symbol"] == "INFY"


def test_meta():
    assert find_quarter("", "Transcript Q1 FY26 call", "2025-07-24") == "Q1 FY26"
    assert find_quarter("", "", "2025-07-24") == "Q1 FY26"
    assert find_quarter("", "", "2026-01-20") == "Q3 FY26"
    assert find_call_date("held on July 24, 2025 ...", "2000-01-01") == "2025-07-24"
    assert find_call_date("held on 24th July 2025 ...", "2000-01-01") == "2025-07-24"


def test_chunking_keeps_everything():
    text = "\n\n".join(f"Speaker {i}: " + "word " * 200 for i in range(60))
    chunks = chunk_text(text, 5000)
    assert len(chunks) > 3 and all(len(c) <= 5000 + 1500 for c in chunks)
    assert all(f"Speaker {i}:" in "\n".join(chunks) for i in range(60))


def test_grounding_drops_hallucinations():
    transcript = "Our order book stands at Rs 4,200 crore and EBITDA margin was 21.5 percent in the quarter."
    s = Summary.model_validate({
        "company": "X", "tldr": ["Order book Rs 4,200 crore", "Margin hit 25%"],
        "key_metrics": [
            {"metric": "Order book", "value": "Rs 4,200 crore", "evidence": "order book stands at Rs 4,200 crore"},
            {"metric": "Order book", "value": "Rs 9,999 crore", "evidence": "order book stands at Rs 4,200 crore"},
            {"metric": "Made up", "value": "Rs 1 crore", "evidence": "we will triple our revenue next year"}]})
    out = verify(s, transcript, strict=True)
    assert [m.value for m in out.key_metrics] == ["Rs 4,200 crore"]
    assert out.grounding["dropped"] == 2 and out.tldr == ["Order book Rs 4,200 crore"]


def test_extract_demo_pdf_speaker_turns():
    ex = extract_pdf("samples/demo_transcript.pdf")
    turns = [t for t in ex.text.split("\n\n") if t.startswith(("Moderator:", "Rahul Mehta (CEO):", "Priya Nair (CFO):", "Anil Shah"))]
    assert len(turns) == 8  # every speaker change starts a new paragraph
    assert "order book stands at Rs 4,200 crore" in ex.text


def test_extract_strips_headers_footers_and_hyphens(tmp_path):
    import pymupdf
    doc = pymupdf.open()
    for i in range(5):
        p = doc.new_page()
        p.insert_text((50, 30), "Acme Ltd - Earnings Call Transcript", fontsize=9)
        p.insert_text((50, 80), f"Moderator: Opening remark number {i} about the sustain-", fontsize=10)
        p.insert_text((50, 95), f"able growth plan {chr(97 + i) * 3}.", fontsize=10)
        for j in range(8):
            p.insert_text((50, 120 + 14 * j), f"Unique filler sentence {i}-{j} " + "alpha beta gamma " * (i + j + 1), fontsize=9)
        p.insert_text((280, 820), f"Page {i + 1} of 5", fontsize=8)
    path = str(tmp_path / "t.pdf")
    doc.save(path)
    ex = extract_pdf(path)
    assert "Earnings Call Transcript" not in ex.text and "Page 1 of 5" not in ex.text
    assert "sustainable growth plan aaa." in ex.text and ex.pages == 5


def test_end_to_end_mock(tmp_path):
    from app import config
    from app.db import DB
    from app.pipeline import process
    from app.serve.hub import Hub
    from app.summarize.llm import LLM

    async def run():
        db, hub = DB(tmp_path / "e2e.db"), Hub()
        fid, _ = db.register(Filing("BSE", "1", "Demo Industries Limited", "999999", "", "Transcript Q1 FY27",
                                    "2026-07-25", "http://x/demo.pdf", "transcript"))
        import shutil, hashlib
        url = "http://x/demo.pdf"
        shutil.copy("samples/demo_transcript.pdf", config.RAW_DIR / f"{hashlib.md5(url.encode()).hexdigest()}.pdf")
        await process(fid, db, hub, LLM())
        return db.get(fid)

    row = asyncio.run(run())
    assert row["status"] == "done", row["error"]
    s = json.loads(row["summary_json"])
    assert s["quarter"] == "Q1 FY27" and s["call_date"] == "2026-07-24"
    assert s["key_metrics"][0]["value"] == "Rs 4,200 crore" and s["grounding"]["dropped"] == 0
