"""Phase 3. raw_text.csv -> clean.csv (all rows kept, classify flag) + source_counts.csv + bias_baseline.csv.
Short rows stay: they are often happy customers, and dropping them would inflate the negative skew."""
import collections
import csv
import os
import re

MIN_CHARS, MAX_CHARS = 40, 1200
rows = list(csv.DictReader(open("data/raw_text.csv", encoding="utf-8")))
os.makedirs("data/out", exist_ok=True)

def context(r):
    """Reddit only: subreddit + thread title taken from the permalink slug (the text alone often lacks it)."""
    if r["source"] != "reddit":
        return ""
    m = re.search(r"/comments/\w+/([^/]+)/", r["url"])
    title = m.group(1).replace("_", " ") if m else ""
    return f"r/{r['query_or_sub']}" + (f" | thread: {title}" if title and r["doc_type"] == "comment" else "")


for r in rows:
    r["context"] = context(r)
    r["text"] = r["text"][:MAX_CHARS]
    r["classify"] = "yes" if len(r["text"]) >= MIN_CHARS else "no"
cols = list(rows[0].keys())
with open("data/clean.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, cols); w.writeheader(); w.writerows(rows)

by = collections.defaultdict(list)
for r in rows:
    by[r["source"]].append(r)

with open("data/out/source_counts.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f); w.writerow(["source", "kind", "rows_kept", "to_classify", "short_not_classified"])
    for s, g in sorted(by.items()):
        y = sum(r["classify"] == "yes" for r in g)
        w.writerow([s, g[0]["kind"], len(g), y, len(g) - y])

# Complaint-skew baseline: star distribution over ALL rows (short ones included) per rated source.
with open("data/out/bias_baseline.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f); w.writerow(["source", "rated_rows", "pct_1star", "pct_2star", "pct_3star", "pct_4star", "pct_5star", "pct_1to2star"])
    for s, g in sorted(by.items()):
        rated = [int(r["rating"]) for r in g if r["rating"]]
        if not rated:
            continue
        c = collections.Counter(rated); n = len(rated)
        p = [round(100 * c[i] / n, 1) for i in range(1, 6)]
        w.writerow([s, n, *p, round(p[0] + p[1], 1)])

print(open("data/out/source_counts.csv").read()); print(open("data/out/bias_baseline.csv").read())
