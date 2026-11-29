import os, sys, time
import httpx
from dotenv import load_dotenv

load_dotenv()
model = sys.argv[1] if len(sys.argv) > 1 else os.getenv("GEMINI_MODEL", "")
key = os.getenv("GEMINI_API_KEY", "")
print("model:", model, "| key set:", bool(key))

t = time.time()
r = httpx.post(
    f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
    headers={"x-goog-api-key": key},
    json={"contents": [{"parts": [{"text": "Reply with a JSON object containing ok=true"}]}],
          "generationConfig": {"responseMimeType": "application/json"}},
    timeout=httpx.Timeout(240, connect=60),
)
print("status:", r.status_code, "| seconds:", round(time.time() - t, 1))
print(r.text[:400])