# Concall Pipeline — real-time NSE/BSE earnings-call summaries

Watches NSE + BSE for earnings-call transcripts, extracts the PDF text, produces a **grounded** structured summary
with an LLM, and serves it through a UI, a REST API and a WebSocket feed. One process, one command.

```
 NSE poll ┐                                        ┌─> SQLite ──> REST + UI (/)
          ├─> classify -> watchlist -> dedupe ─> queue ─> download -> extract -> map-reduce LLM -> grounding check ─┤
 BSE poll ┘                                        └─> WebSocket hub (/ws)  ── pushes every finished summary
```

## Run it

```bash
cp .env.example .env        # add GEMINI_API_KEY (free tier works) — or set LLM_PROVIDER=openai_compat for Groq etc.
./run.sh                    # creates venv, installs deps, starts watcher + UI + WebSocket on http://localhost:8000
# or:  docker compose up --build
```

No API key / no network? `LLM_PROVIDER=mock ./run.sh` runs the plumbing with a fake model. Tests: `pytest tests/test_core.py`.

| Thing | Where |
|---|---|
| UI (browse companies, read summaries, live updates) | `http://localhost:8000/` |
| REST | `GET /api/filings`, `/api/filings/{id}`, `/api/filings/{id}/summary.md`, `/api/filings/{id}/transcript.txt`, `POST /api/filings/{id}/retry` |
| WebSocket | `ws://localhost:8000/ws` (`?replay=N` first sends the N latest summaries) |
| Example subscriber | `python scripts/ws_client.py` |
| Backfill | `python -m app.backfill --days 120 [--company infosys] [--process]` |

WebSocket messages: `{"type":"hello"}`, `{"type":"status","id":3,"status":"summarizing"}`,
`{"type":"summary","data":{...full summary JSON...}}`. Downstream services only need the `summary` events.

## Design decisions

**Stage 1 — watch & ingest** (`app/watch`). NSE needs a cookie from the homepage and browser headers on the same client; on
401/403 the session is re-warmed. BSE needs `Origin`/`Referer` and is paged. All requests go through one helper with a
per-host throttle, exponential backoff, and `Retry-After` support. Filings are classified by subject text
(`transcript` + a call/earnings/analyst keyword; AGM/postal-ballot filings excluded). **De-duplication** key =
normalised company name (`Infosys Ltd.` == `INFOSYS LIMITED`) + filing date + kind, so the same call filed on NSE and BSE
becomes *one* record holding both source URLs (and both identifiers); a SHA-256 of the PDF catches the rest. Downloads are
cached on disk by URL and validated (`%PDF`, size cap, BSE `AttachLive`→`AttachHis` fallback). The poll re-scans a
small lookback window each cycle; idempotent registration makes that safe and means a missed cycle self-heals.

**Stage 2 — extract** (`app/extract`). PyMuPDF; two-column detection by block position; header/footer removal by finding
lines repeated across ≥40% of pages (digits normalised, so "Page 3 of 40" goes too); de-hyphenation; every speaker change
starts a new paragraph (`Moderator:`, `Name (CEO):`, `Name - Firm:`). Pages with almost no text fall back to Tesseract OCR if installed.
Quarter and call date come from the text/subject, else the Indian fiscal calendar.

**Stage 3 — summarise** (`app/summarize`). *Map-reduce*: split on speaker-turn boundaries into ~24k-char chunks (one
turn of overlap) → per-chunk extraction → merge/dedupe → one reduce call writes the final schema. **Faithfulness is enforced
in code, not just in the prompt:** every item must carry a verbatim `evidence` quote; `verify.py` checks the quote exists
in the transcript (4-gram overlap tolerates whitespace/OCR noise) and that every number in a metric value appears in the
transcript. Failing items are dropped (`STRICT_GROUNDING=true`) or flagged; TL;DR lines containing unsupported numbers are
removed. The summary records how many items were checked/dropped. A failed chunk doesn't kill the run (`chunks_failed`).

**Stage 4 — serve** (`app/serve`). FastAPI; an in-memory hub fans out to WebSocket clients and drops slow ones so a bad
subscriber can never block the pipeline. State lives in SQLite, so a restart resumes unfinished filings and retries failures
(`MAX_ATTEMPTS`). Vanilla-JS UI, no build step.

**Schema changes vs the brief:** added `evidence` + `verified` per item (auditability), `source_urls` (a call can be on both
exchanges), `tone` (bonus sentiment score), and `grounding` stats. The original fields are all still present.

**Bonuses covered:** download cache, tone score, audio-only filings tracked as `awaiting_transcript` and superseded when the
transcript arrives, backfill command.

## Limitations / known issues (please read)

- **I could not test against live NSE/BSE.** The development sandbox had no access to either exchange. The endpoint
  parameters and JSON field names (`sm_name`, `attchmntFile`, `an_dt`, `SLONGNAME`, `ATTACHMENTNAME`, …) come from the public
  APIs as I know them and may have drifted; both are isolated in `watch/nse.py` and `watch/bse.py` (~40 lines each).
  First thing to do: run `python -m app.backfill --days 30` and look at the logs. NSE also blocks some cloud/datacenter IPs.
- Everything else (extraction, chunking, grounding, dedupe, DB, API, WebSocket, UI) is covered by `tests/test_core.py` and a
  live run against a synthetic PDF with a mock LLM. **Summary quality on real transcripts is unmeasured.** `samples/` holds only
  a synthetic demo, not real company outputs — generate those with the commands in `samples/README.md`.
- Grounding is lexical: it catches invented numbers and fabricated quotes, not a real quote used in the wrong context.
  Numbers spoken as words ("twenty percent") can't be matched, so such metrics may be dropped.
- Classification is keyword-based; unusual subject lines can be missed or (rarely) over-matched.
- Scanned transcripts need Tesseract (`pytesseract`, included in the Docker image).
- Single process, in-memory queue and WebSocket hub: fine for one instance, not horizontally scalable.
- Speaker detection is a regex; a wrapped line such as `Capital expenditure: ...` can be mistaken for a speaker.

## With more time

Verify/adjust the exchange clients against live responses and add recorded-fixture tests; use XBRL metadata instead of
subject keywords for classification; per-claim entailment check (LLM or NLI) on top of the lexical check; an eval set of
hand-labelled transcripts; Redis/Postgres + a proper job queue; auth and per-client filters on the WebSocket (by symbol);
re-poll the transcript for audio-only filings; sentiment by speaker and by Q&A vs prepared remarks.
