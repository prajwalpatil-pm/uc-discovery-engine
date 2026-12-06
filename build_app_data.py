"""Build data/app_data.csv for the public app: labels + short quote + citation fields, NO full post text."""
import csv
import json

src = {r["id"]: r for r in csv.DictReader(open("data/clean.csv", encoding="utf-8"))}
cols = ["id", "source", "date", "rating", "url", "doc_type", "context", "relevant", "reviewer_type", "trigger_event", "service_category", "city", "household", "tenure", "discovery_channel",
        "rebook_platform", "rebook_same_pro_offline", "rebook_evidence", "barrier_primary", "off_app_alternative", "repeat_trigger",
        "unmet_need", "evidence_quote", "confidence"]
n = 0
with open("data/app_data.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, cols); w.writeheader()
    for l in open("data/labelled.jsonl", encoding="utf-8"):
        j = json.loads(l)
        if j["status"] != "ok" or j["relevant"] != "yes":
            continue
        s = src[j["id"]]
        w.writerow({**{k: s.get(k, "") for k in ("id", "source", "date", "rating", "url", "doc_type")},
                    "context": s["context"].split("|")[0].strip(), **{k: j.get(k, "") for k in cols[7:] if k != "barrier_primary"},
                    "barrier_primary": (j.get("barriers") or ["unclear"])[0]}); n += 1
print(n, "relevant rows ->", "data/app_data.csv")
