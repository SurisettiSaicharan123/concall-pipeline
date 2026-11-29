import json, sys
sys.path.insert(0, ".")
from app import config
from app.db import DB
from app.models import Summary
from app.summarize.render import to_markdown
from app.summarize.verify import verify

db = DB(config.DB_PATH)
for r in db._q("SELECT * FROM filings WHERE status='done'"):
    t = (config.TEXT_DIR / f"{r['id']}.txt").read_text(encoding="utf-8")
    p = json.loads(r["summary_json"])
    s = Summary.model_validate({k: v for k, v in p.items() if k != "id"})
    before = (s.grounding.get("checked"), s.grounding.get("dropped"))
    prev = {k: v for k, v in s.grounding.items() if k in ("chunks", "chunks_failed")}
    s = verify(s, t, config.STRICT_GROUNDING)
    s.grounding.update(prev)
    print(f"{r['company']}: dropped before {before[1]} -> now {s.grounding['dropped']} of {s.grounding['checked']}")
    payload = {"id": r["id"], **s.model_dump()}
    db.update(r["id"], summary_json=json.dumps(payload, ensure_ascii=False), summary_md=to_markdown(s))