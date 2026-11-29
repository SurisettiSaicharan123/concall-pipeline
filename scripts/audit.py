import json, pathlib, re

def norm(s):
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9%]+", " ", s.lower())).strip()

NUM = re.compile(r"\d[\d,]*\.?\d*")
SPLIT = re.compile(r"\.{2,}|\u2026")
tot = good = 0
for d in sorted(pathlib.Path("samples").iterdir()):
    f = d / "summary.json"
    if not f.exists() or d.name.startswith("DEMO"):
        continue
    s = json.loads(f.read_text(encoding="utf-8"))
    raw = (d / "transcript.txt").read_text(encoding="utf-8")
    t = norm(raw)
    ev = [x["evidence"] for k in ("management_commentary", "guidance", "risks", "segment_performance", "key_metrics", "notable_qa")
          for x in s[k] if x.get("evidence")]
    miss = []
    for e in ev:
        parts = [p for p in SPLIT.split(e) if len(norm(p).split()) >= 3]
        bad = [p for p in parts if norm(p) not in t]
        if not parts or bad:
            miss.append(bad[0] if bad else e)
    tnums = {n.replace(",", "").rstrip(".") for n in NUM.findall(raw)}
    badn = [(x, n) for x in s["tldr"] for n in {a.replace(",", "").rstrip(".") for a in NUM.findall(x)} if n not in tnums]
    tot += len(ev); good += len(ev) - len(miss)
    print(f"\n{s['company']}: quotes verbatim {len(ev) - len(miss)}/{len(ev)} | TL;DR numbers not in transcript: {len(badn)}")
    for e in miss[:3]:
        print("   NOT FOUND:", e)
print(f"\nTOTAL verbatim: {good}/{tot}")