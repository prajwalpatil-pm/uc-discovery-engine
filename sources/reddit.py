"""Reddit from saved PullPush files (pp_c_* = comments, pp_s_* = posts). Brand mentions only, whole-word match."""
import glob
import json
import os

from common import BRAND, iso, row

DATA = os.path.join(os.path.dirname(__file__), "..", "..", "data_raw")


def collect():
    out = []
    for f in sorted(glob.glob(os.path.join(DATA, "pp_*.json"))):
        is_comment = os.path.basename(f).startswith("pp_c_")
        for e in json.load(open(f, encoding="utf-8")).get("data", []):
            text = e.get("body", "") if is_comment else (e.get("title", "") + ". " + (e.get("selftext") or ""))
            if not BRAND.search(text):
                continue
            link = e.get("permalink", "")
            out.append(row("rd:" + e["id"], "reddit", text, "comment" if is_comment else "post",
                           date=iso(e["created_utc"]), url="https://reddit.com" + link if link else "",
                           query_or_sub=e.get("subreddit", "")))
    return out
