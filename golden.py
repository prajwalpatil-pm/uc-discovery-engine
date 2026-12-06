"""Golden set (20 hand-labelled rows).
  python golden.py sample                      -> data/golden_blank.xlsx (dropdowns) + data/golden_ids.txt
  python golden.py score [ai.jsonl] [--holdout] -> agreement + Cohen's kappa per field
You fill data/golden_blank.xlsx, save it as data/golden_human.xlsx, BEFORE looking at any AI output."""
import collections
import csv
import json
import random
import sys

from openpyxl import Workbook, load_workbook
from openpyxl.worksheet.datavalidation import DataValidation

from schema import FIELDS, HOLDOUT_FIELDS_SKIP, UNCLEAR

QUOTA = {"appstore": 6, "playstore": 6, "reddit": 8}  # 20 rows
FIELD_NAMES = list(FIELDS)
HEAD = ["id", "holdout", "source", "rating", "url", "text"] + FIELD_NAMES


def sample():
    rows = [r for r in csv.DictReader(open("data/clean.csv", encoding="utf-8")) if r["classify"] == "yes"]
    rnd = random.Random(42)
    pick = []
    for s, n in QUOTA.items():
        g = [r for r in rows if r["source"] == s]
        if s != "reddit":  # half low-star, half high-star so both ends are tested
            low = [r for r in g if int(r["rating"]) <= 2]; high = [r for r in g if int(r["rating"]) >= 4]
            pick += rnd.sample(low, n // 2) + rnd.sample(high, n - n // 2)
        else:
            pick += rnd.sample(g, n)
    rnd.shuffle(pick)
    hold = {r["id"] for r in pick[:8]}  # frozen hold-out: do not tune the prompt on these
    wb = Workbook(); ws = wb.active; ws.title = "golden"; ws.append(HEAD)
    for r in pick:
        ws.append([r["id"], "yes" if r["id"] in hold else "no", r["source"], r["rating"], r["url"], r["text"]] + [""] * len(FIELD_NAMES))
    for j, k in enumerate(FIELD_NAMES):
        col = ws.cell(row=1, column=7 + j).column_letter
        dv = DataValidation(type="list", formula1='"' + ",".join(FIELDS[k][1]) + '"', allow_blank=True)
        ws.add_data_validation(dv); dv.add(f"{col}2:{col}21")
        ws.column_dimensions[col].width = 16
    ws.column_dimensions["F"].width = 80
    wb.save("data/golden_blank.xlsx")
    open("data/golden_ids.txt", "w").write("\n".join(r["id"] for r in pick))
    print("20 rows -> data/golden_blank.xlsx ; ids -> data/golden_ids.txt ; hold-out =", len(hold))


def kappa(a, b):
    n = len(a); po = sum(x == y for x, y in zip(a, b)) / n
    ca, cb = collections.Counter(a), collections.Counter(b)
    pe = sum(ca[c] * cb[c] for c in set(a) | set(b)) / n ** 2
    return None if pe == 1 else (po - pe) / (1 - pe)


def score(ai_path, holdout_only):
    ws = load_workbook("data/golden_human.xlsx").active
    hdr = [c.value for c in ws[1]]
    human = {r[0]: dict(zip(hdr, r)) for r in ws.iter_rows(min_row=2, values_only=True) if r[0]}
    ai = {}
    for l in open(ai_path, encoding="utf-8"):
        j = json.loads(l)
        if j.get("status") == "ok":
            j["barrier_primary"] = (j.get("barriers") or [UNCLEAR])[0]; ai[j["id"]] = j
    ids = [i for i, h in human.items() if i in ai and (h["holdout"] == "yes" or not holdout_only)]
    print(f"scored items: {len(ids)} of {len(human)} (AI failed/missing: {len(human) - len(ids)})")
    print(f"{'field':26}{'N':>3}{'agree%':>8}{'kappa':>8}{'specific%':>11}{'cov_you%':>9}{'cov_AI%':>8}")
    for k in FIELD_NAMES:
        h = [human[i][k] or UNCLEAR for i in ids]; m = [ai[i][k] for i in ids]
        if not ids: break
        agree = 100 * sum(x == y for x, y in zip(h, m)) / len(ids)
        top = collections.Counter(h).most_common(1)[0][1] / len(ids)
        kp = "n/a" if (k in HOLDOUT_FIELDS_SKIP or top >= 0.9) else (f"{kappa(h, m):.2f}" if kappa(h, m) is not None else "n/a")
        both = [(x, y) for x, y in zip(h, m) if x != UNCLEAR and y != UNCLEAR]
        sp = f"{100 * sum(x == y for x, y in both) / len(both):.0f} ({len(both)})" if both else "-"
        cov = lambda v: 100 * sum(x not in (UNCLEAR, "none") for x in v) / len(v)  # share where a value was found
        print(f"{k:26}{len(ids):>3}{agree:>8.0f}{kp:>8}{sp:>11}{cov(h):>9.0f}{cov(m):>8.0f}")
    print("\nDisagreements (id | field | you | AI):")
    for i in ids:
        for k in FIELD_NAMES:
            if (human[i][k] or UNCLEAR) != ai[i][k]:
                print(f"  {i} | {k} | {human[i][k] or UNCLEAR} | {ai[i][k]}")


if __name__ == "__main__":
    if sys.argv[1] == "sample":
        sample()
    else:
        args = [a for a in sys.argv[2:] if not a.startswith("--")]
        score(args[0] if args else "data/golden_ai_v1.jsonl", "--holdout" in sys.argv)
