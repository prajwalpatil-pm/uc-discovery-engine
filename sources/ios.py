"""App Store reviews from the saved iTunes RSS pages (reproducible, no web call)."""
import glob
import json
import os

from common import row

DATA = os.path.join(os.path.dirname(__file__), "..", "..", "data_raw")


def collect():
    out = []
    for f in sorted(glob.glob(os.path.join(DATA, "ios_p*.json"))):
        for e in json.load(open(f, encoding="utf-8"))["feed"].get("entry", []):
            if "im:rating" not in e:  # first entry on page 1 is the app itself
                continue
            out.append(row("ios:" + e["id"]["label"], "appstore",
                           e["title"]["label"] + ". " + e["content"]["label"], "review",
                           date=e["updated"]["label"][:10], rating=e["im:rating"]["label"],
                           url=e["link"]["attributes"]["href"] if "link" in e else ""))
    return out
