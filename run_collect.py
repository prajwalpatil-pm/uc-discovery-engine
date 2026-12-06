"""Run every sources/*.py (not starting with _) plus every CSV in inbox/. Writes data/raw_text.csv.
Usage: python run_collect.py [name ...]   (no names = all)"""
import csv
import glob
import hashlib
import importlib
import os
import sys
import collections

from common import COLUMNS, row

OUT = "data/raw_text.csv"


def inbox_rows():
    for f in glob.glob("inbox/*.csv"):
        name = os.path.splitext(os.path.basename(f))[0]
        for i, r in enumerate(csv.DictReader(open(f, encoding="utf-8-sig"))):
            if r.get("text"):
                yield row(f"in:{name}:{i}", name, r["text"], r.get("doc_type", "post"), date=r.get("date", ""),
                          rating=r.get("rating", ""), url=r.get("url", ""), kind=r.get("kind", "brand"))


def main(only):
    sys.path.insert(0, os.getcwd())
    names = [os.path.basename(p)[:-3] for p in glob.glob("sources/*.py") if not os.path.basename(p).startswith("_")]
    rows = []
    for n in sorted(names):
        if only and n not in only:
            continue
        try:
            got = importlib.import_module("sources." + n).collect()
        except Exception as e:  # one broken source must not stop the rest
            print(f"{n}: FAILED {type(e).__name__}: {e}")
            continue
        print(f"{n}: {len(got)}")
        rows += got
    if not only:
        extra = list(inbox_rows())
        print(f"inbox: {len(extra)}")
        rows += extra
    seen_id, seen_txt, kept = set(), set(), []
    for r in rows:
        h = hashlib.md5(r["text"].lower().encode()).hexdigest()
        if r["id"] in seen_id or h in seen_txt:
            continue
        seen_id.add(r["id"]); seen_txt.add(h); kept.append(r)
    os.makedirs("data", exist_ok=True)
    with open(OUT, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, COLUMNS); w.writeheader(); w.writerows(kept)
    print(f"total {len(rows)} -> {len(kept)} after dedupe (id + text)")
    print(dict(collections.Counter((r["source"], r["kind"]) for r in kept)))


if __name__ == "__main__":
    main(sys.argv[1:])
