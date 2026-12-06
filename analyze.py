"""Phase 5. data/labelled.jsonl + clean.csv -> data/out/*.csv (aggregates only, no post text).
Every share carries n and a 95% Wilson interval; n < 10 is flagged. Silent-churn figures are lower bounds."""
import collections
import csv
import json
import math
import os

OUT = "data/out"
src = {r["id"]: r for r in csv.DictReader(open("data/clean.csv", encoding="utf-8"))}
lab = [json.loads(l) for l in open("data/labelled.jsonl", encoding="utf-8")]
ok = [r for r in lab if r["status"] == "ok"]
rel = [r for r in ok if r["relevant"] == "yes"]
for r in ok:
    s = src[r["id"]]; r["source"] = s["source"]; r["rating"] = s["rating"]
    r["band"] = "" if not s["rating"] else ("1-2" if int(s["rating"]) <= 2 else "3" if s["rating"] == "3" else "4-5")
    r["barrier_primary"] = (r.get("barriers") or ["unclear"])[0]


def wilson(k, n):
    if n == 0:
        return "", ""
    p, z = k / n, 1.96
    d = 1 + z * z / n; c = p + z * z / (2 * n); m = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return round(100 * (c - m) / d, 1), round(100 * (c + m) / d, 1)


def write(name, header, rows):
    with open(f"{OUT}/{name}", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(header); w.writerows(rows)


def share_row(label, k, n):
    lo, hi = wilson(k, n)
    return [label, k, n, round(100 * k / n, 1) if n else "", lo, hi, "low n" if n < 10 else ""]


SH = ["n_hit", "n_base", "share_pct", "ci_low", "ci_high", "flag"]

# 1. coverage: relevant share per source; failed rows are counted, not hidden
rows = []
for s in sorted({src[r["id"]]["source"] for r in lab}):
    allr = [r for r in lab if src[r["id"]]["source"] == s]
    n_ok = sum(r["status"] == "ok" for r in allr); k = sum(r.get("relevant") == "yes" for r in allr if r["status"] == "ok")
    rows.append([s, len(allr), len(allr) - n_ok, *share_row("relevant", k, n_ok)[1:]])
write("coverage.csv", ["source", "labelled", "failed"] + SH, rows)

# 2. field distributions among relevant items, overall and per source
rows = []
for f in ("reviewer_type", "trigger_event", "service_category", "city", "rebook_platform", "rebook_same_pro_offline",
          "rebook_evidence", "barrier_primary", "off_app_alternative", "repeat_trigger"):
    for grp, items in [("all", rel)] + [(s, [r for r in rel if r["source"] == s]) for s in sorted({r["source"] for r in rel})]:
        c = collections.Counter(r.get(f, "unclear") for r in items)
        for v, k in c.most_common():
            rows.append([f, grp, v] + share_row(v, k, len(items))[1:])
write("field_distributions.csv", ["field", "group", "value"] + SH, rows)

# 3. bias views: top barriers split by trigger_event and by rating band
rows = []
for split in ("trigger_event", "band", "source"):
    for g in sorted({r.get(split) for r in rel} - {None, ""}):
        items = [r for r in rel if r.get(split) == g]
        for b, k in collections.Counter(r["barrier_primary"] for r in items).most_common():
            rows.append([split, g, b] + share_row(b, k, len(items))[1:])
write("barriers_by_bias_split.csv", ["split", "group", "barrier"] + SH, rows)

# 4. rebooking picture (lower bounds): who said they did not rebook, who moved offline, to what
no_rebook = [r for r in rel if r["rebook_platform"] == "no"]
rows = [["rebook_platform=yes"] + share_row("", sum(r["rebook_platform"] == "yes" for r in rel), len(rel))[1:],
        ["rebook_platform=intends"] + share_row("", sum(r["rebook_platform"] == "intends" for r in rel), len(rel))[1:],
        ["rebook_platform=no"] + share_row("", len(no_rebook), len(rel))[1:],
        ["same_pro_offline=yes (lower bound)"] + share_row("", sum(r["rebook_same_pro_offline"] == "yes" for r in rel), len(rel))[1:],
        ["off_app_alternative given (lower bound)"] + share_row("", sum(r["off_app_alternative"] not in ("unclear", "none") for r in rel), len(rel))[1:],
        ["among rebook=no: off_app_alternative given"] + share_row("", sum(r["off_app_alternative"] not in ("unclear", "none") for r in no_rebook), len(no_rebook))[1:]]
write("rebooking_lower_bounds.csv", ["measure"] + SH, rows)

# 5. opportunity table: each barrier, share of relevant items and of did-not-rebook items
rows = []
for b in sorted({r["barrier_primary"] for r in rel} - {"none", "unclear"}):
    k_all = sum(r["barrier_primary"] == b for r in rel); k_no = sum(r["barrier_primary"] == b for r in no_rebook)
    k_inc = sum(r["barrier_primary"] == b and r["trigger_event"] == "incident" for r in rel)
    ex = [r for r in rel if r["barrier_primary"] == b]
    lo, hi = wilson(k_all, len(rel))
    rows.append([b, k_all, len(rel), round(100 * k_all / len(rel), 1) if rel else "", lo, hi, k_no, len(no_rebook),
                 round(100 * k_no / len(no_rebook), 1) if no_rebook else "", len({r["source"] for r in ex}),
                 "low n" if k_all < 10 else ""])
rows.sort(key=lambda r: -r[1])
write("opportunities.csv", ["barrier", "n_items", "n_relevant", "share_of_relevant_pct", "ci_low", "ci_high", "n_among_no_rebook",
                           "n_no_rebook", "share_of_no_rebook_pct", "n_sources", "flag"], rows)

print(f"labelled {len(lab)} | ok {len(ok)} | failed {len(lab) - len(ok)} | relevant {len(rel)} | no_rebook {len(no_rebook)}")
print(open(f"{OUT}/opportunities.csv", encoding="utf-8").read())


# 6. Play Store barrier shares re-weighted to the published star mix.
# Weight per star = published share / sample share. Short unclassified rows count as "no barrier" (they name none).
pub = {int(r["stars"]): float(r["published_pct"]) for r in csv.DictReader(open(f"{OUT}/play_vs_published.csv"))}
play = [r for r in src.values() if r["source"] == "playstore"]
samp = {s: sum(r["rating"] == str(s) for r in play) / len(play) * 100 for s in range(1, 6)}
w = {s: pub[s] / samp[s] for s in pub}
bar = {r["id"]: (r["barrier_primary"] if r["relevant"] == "yes" else "none") for r in ok}
tot_w = sum(w[int(r["rating"])] for r in play)
rows = []
for b in sorted({v for v in bar.values()} - {"none", "unclear"}):
    hit = [r for r in play if bar.get(r["id"]) == b]
    rows.append([b, len(hit), round(100 * len(hit) / len(play), 1), round(100 * sum(w[int(r["rating"])] for r in hit) / tot_w, 1)])
rows.sort(key=lambda r: -r[1])
write("play_barriers_reweighted.csv", ["barrier", "n_rows", "share_of_all_play_reviews_unweighted_pct", "share_reweighted_to_published_stars_pct"], rows)
print("play reweighted:", [(r[0], r[2], r[3]) for r in rows[:5]])
