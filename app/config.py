import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

ROOT = Path(__file__).resolve().parent.parent
DATA = Path(os.getenv("DATA_DIR", ROOT / "data")).resolve()
RAW_DIR = DATA / "raw"
TEXT_DIR = DATA / "transcripts"
for d in (DATA, RAW_DIR, TEXT_DIR):
    d.mkdir(parents=True, exist_ok=True)

DB_PATH = DATA / "pipeline.db"

LLM_PROVIDER = os.getenv("LLM_PROVIDER", "gemini").lower()
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
LLM_BASE_URL = os.getenv("LLM_BASE_URL", "https://api.groq.com/openai/v1")
LLM_API_KEY = os.getenv("LLM_API_KEY", "")
LLM_MODEL = os.getenv("LLM_MODEL", "llama-3.3-70b-versatile")
LLM_MIN_INTERVAL = float(os.getenv("LLM_MIN_INTERVAL", "4"))
LLM_CONCURRENCY = int(os.getenv("LLM_CONCURRENCY", "2"))

POLL_INTERVAL = int(os.getenv("POLL_INTERVAL", "90"))
LOOKBACK_DAYS = int(os.getenv("LOOKBACK_DAYS", "2"))
WATCHLIST = [w.strip() for w in os.getenv("WATCHLIST", "").split(",") if w.strip()]
MAX_ATTEMPTS = int(os.getenv("MAX_ATTEMPTS", "3"))
WORKERS = int(os.getenv("WORKERS", "2"))

CHUNK_CHARS = int(os.getenv("CHUNK_CHARS", "24000"))
STRICT_GROUNDING = os.getenv("STRICT_GROUNDING", "true").lower() == "true"
MIN_TRANSCRIPT_CHARS = int(os.getenv("MIN_TRANSCRIPT_CHARS", "2000"))

HOST = os.getenv("HOST", "0.0.0.0")
PORT = int(os.getenv("PORT", "8000"))
