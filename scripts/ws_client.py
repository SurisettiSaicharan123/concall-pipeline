"""Example downstream consumer:  python scripts/ws_client.py [ws://localhost:8000/ws?replay=3]"""
import asyncio
import json
import sys

import websockets  # pip install websockets


async def main(url):
    async for ws in websockets.connect(url):  # auto-reconnect
        try:
            async for raw in ws:
                m = json.loads(raw)
                if m["type"] == "summary":
                    d = m["data"]
                    print(f"[{d['quarter']}] {d['company']}: " + " | ".join(d["tldr"][:2]))
        except websockets.ConnectionClosed:
            continue

asyncio.run(main(sys.argv[1] if len(sys.argv) > 1 else "ws://localhost:8000/ws"))
