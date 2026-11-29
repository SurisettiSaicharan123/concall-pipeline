# Samples

`DEMO_synthetic_offline_run/` is **not real data**: it is a made-up company ("Demo Industries Limited"), a made-up
transcript, and the output of the **mock** LLM, produced to prove the plumbing (PDF -> text -> map-reduce ->
grounding check -> JSON/Markdown) works offline. It says nothing about summary quality.

Real samples (3+ companies) need network access to NSE/BSE and an LLM key. Generate them with:

    python -m app.backfill --days 120 --process     # pulls watchlist companies, runs the full pipeline
    python scripts/export_samples.py samples        # writes transcript.txt + summary.json + summary.md per company
