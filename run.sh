#!/usr/bin/env bash
# One command: installs deps (first run) and starts watcher + UI + WebSocket on :8000
set -e
cd "$(dirname "$0")"
[ -d .venv ] || python3 -m venv .venv
. .venv/bin/activate
pip install -q -r requirements.txt
[ -f .env ] || cp .env.example .env
exec python -m app
