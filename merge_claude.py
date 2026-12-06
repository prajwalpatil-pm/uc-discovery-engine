"""Merge Claude-labelled batches into data/labelled.jsonl after the same validation classify.py uses.
Also reports agreement with the Groq labels on overlapping rows (a cross-model reliability check)."""
import collections
import csv
import glob
import json

from classify import SUB_CITY, check
from schema import FIELDS, UNCLEAR

clean = {r["id"]: r for r in csv.DictReader(open("data/clean.csv", encoding="utf-8"))}
out, bad, seen = [], collections.Counter(), set()
for path in sorted(glob.glob("data/claude_batches/out_*.jsonl")):
    for n, line in enumerate(open(path, encoding="utf-8"), 1):
        try:
            it = json.loads(line)
        except json.JSONDecodeError:
            bad["unparseable line"] += 1; continue
        r = clean.get(it.get("id"))
        if r is None or it["id"] in seen:
            bad["unknown or duplicate id"] += 1; continue
        seen.add(it["id"])
        problems = check(it, r["text"])
        if problems:
            out.append({"id": it["id"], "status": "failed", "errors": problems, "model": "claude-sonnet"}); bad[problems[0][:40]] += 1; continue
        if it["relevant"] == "no":
            it = {**it, **{k: UNCLEAR for k in FIELDS}, "relevant": "no", "rebook_evidence": "none", "barriers": [UNCLEAR]}
        elif it["city"] == UNCLEAR and r["query_or_sub"].lower() in SUB_CITY:
            it = {**it, "city": SUB_CITY[r["query_or_sub"].lower()], "city_source": "subreddit"}
        out.append({**it, "status": "ok", "model": "claude-sonnet"})
with open("data/labelled.jsonl", "w", encoding="utf-8") as f:
    f.writelines(json.dumps(o, ensure_ascii=False) + "\n" for o in out)
print(f"{len(out)} labelled, {sum(o['status'] == 'ok' for o in out)} ok, problems: {dict(bad)}")

# cross-model agreement on rows both models labelled
groq = {j["id"]: j for j in map(json.loads, open("data/labelled_groq.jsonl", encoding="utf-8")) if j["status"] == "ok"}
mine = {o["id"]: o for o in out if o["status"] == "ok"}
both = [i for i in groq if i in mine]
print(f"overlap with Groq: {len(both)} rows")
for k in ["relevant", "reviewer_type", "trigger_event", "service_category", "rebook_platform", "rebook_evidence", "off_app_alternative", "repeat_trigger"]:
    a = sum(groq[i][k] == mine[i][k] for i in both)
    print(f"  {k:22} {100 * a / len(both):.0f}%") if both else None
pb = sum((groq[i].get("barriers") or [""])[0] == mine[i]["barriers"][0] for i in both)
print(f"  {'barrier_primary':22} {100 * pb / len(both):.0f}%") if both else None
