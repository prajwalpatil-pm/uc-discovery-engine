"""Compare our Play Store sample's star mix with the app's published overall star counts (one public call)."""
import csv

from google_play_scraper import app

h = app("com.urbanclap.urbanclap", lang="en", country="in")["histogram"]  # [1-star .. 5-star] counts
tot = sum(h)
mine = [r for r in csv.DictReader(open("data/clean.csv", encoding="utf-8")) if r["source"] == "playstore"]
with open("data/out/play_vs_published.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow(["stars", "published_pct", "our_sample_pct"])
    for s in range(1, 6):
        w.writerow([s, round(100 * h[s - 1] / tot, 1), round(100 * sum(r["rating"] == str(s) for r in mine) / len(mine), 1)])
print(open("data/out/play_vs_published.csv").read(), "published total ratings:", tot)
