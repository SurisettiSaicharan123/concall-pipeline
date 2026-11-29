import json, sys
sys.path.insert(0, ".")
from app import config
from app.db import DB
from app.extract.meta import find_call_date, find_quarter
from app.models import Summary
from app.summarize.render import to_markdown

db = DB(config.DB_PATH)
for r in db._q("SELECT * FROM filings WHERE status='done'"):
    t = (config.TEXT_DIR / f"{r['id']}.txt").read_text(encoding="utf-8")
    cd = find_call_date(t, r["filed_date"])
    q = find_quarter(t, r["subject"], cd)
    p = json.loads(r["summary_json"])
    print(r["company"], p["call_date"], "->", cd, "|", p["quarter"], "->", q)
    p["call_date"], p["quarter"] = cd, q
    s = Summary.model_validate({k: v for k, v in p.items() if k != "id"})
    db.update(r["id"], call_date=cd, quarter=q,
              summary_json=json.dumps(p, ensure_ascii=False), summary_md=to_markdown(s))