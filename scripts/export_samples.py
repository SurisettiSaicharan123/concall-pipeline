"""Write samples/<company>/{transcript.txt,summary.json,summary.md} for every finished filing.
Usage: python scripts/export_samples.py [outdir]"""
import json
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

from app import config
from app.db import DB

out = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "samples")
db = DB(config.DB_PATH)
for r in db._q("SELECT * FROM filings WHERE status='done'"):
    d = out / re.sub(r"[^a-z0-9]+", "_", f"{r['company']}_{r['quarter']}".lower()).strip("_")
    d.mkdir(parents=True, exist_ok=True)
    src = config.TEXT_DIR / f"{r['id']}.txt"
    if src.exists():
        (d / "transcript.txt").write_text(src.read_text(encoding="utf-8"), encoding="utf-8")
    (d / "summary.json").write_text(json.dumps(json.loads(r["summary_json"]), indent=2, ensure_ascii=False), encoding="utf-8")
    (d / "summary.md").write_text(r["summary_md"], encoding="utf-8")
    print("wrote", d)
