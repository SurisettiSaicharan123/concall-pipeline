import json, pathlib, re

for d in sorted(pathlib.Path("samples").iterdir()):
    f = d / "summary.json"
    if not f.exists():
        continue
    s = json.loads(f.read_text(encoding="utf-8"))
    g = s["grounding"]
    t = (d / "transcript.txt").read_text(encoding="utf-8")
    tn = re.sub(r"[^a-z0-9% ]+", " ", t.lower())
    nums = [m["value"] for m in s["key_metrics"]]
    print(f"\n=== {s['company']} | {s['quarter']} | call {s['call_date']} ===")
    print(f"transcript chars: {len(t):,} | chunks: {g.get('chunks')} (failed {g.get('chunks_failed')})")
    print(f"grounding: checked {g.get('checked')}, dropped {g.get('dropped')}, flagged {g.get('flagged')}")
    print(f"items kept -> commentary {len(s['management_commentary'])}, guidance {len(s['guidance'])}, "
          f"segments {len(s['segment_performance'])}, metrics {len(s['key_metrics'])}, "
          f"Q&A {len(s['notable_qa'])}, risks {len(s['risks'])}")
    print("tone:", s["tone"]["label"], s["tone"]["score"])
    print("TL;DR:")
    for x in s["tldr"]:
        print("  -", x)
    print("first 3 metrics:", nums[:3])