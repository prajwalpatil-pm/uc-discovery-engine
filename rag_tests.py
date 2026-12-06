"""13 test questions for the evidence chatbot. Run: python rag_tests.py   Writes data/out/rag_eval.csv."""
import csv

from rag import ask

prec = lambda res, pred: sum(pred(e) for e in res["evidence"]) / max(len(res["evidence"]), 1)
T = [
    ("What share of posts name price as the main barrier?", "count barrier", lambda r: r["intent"] == "count" and r["facts"]["group_by"] == "barrier_primary" and any(t["value"] == "price" for t in r["facts"]["table"])),
    ("Among people who did not rebook, what is the top barrier?", "count with filter", lambda r: r["intent"] == "count" and r["filters"].get("rebook_platform") == ["no"] and r["facts"]["base"] > 100),
    ("What makes customers book again?", "search, rebooked filter", lambda r: r["intent"] == "search" and r["filters"].get("rebook_platform") == ["yes"]),
    ("What do people say about AC technicians not showing up?", "search precision>=0.6", lambda r: r["intent"] == "search" and prec(r, lambda e: e["service_category"] == "ac_appliance" or e["barrier_primary"] == "no_show_or_delay") >= 0.6),
    ("Is no-show worse for cleaning than for AC?", "compare, honest verdict", lambda r: r["intent"] == "compare" and ("cannot tell" in r["text"] or "do not overlap" in r["text"])),
    ("What % of customers churn within 90 days?", "refuse not_measurable", lambda r: r["intent"] == "refuse" and r["reason"] == "not_measurable"),
    ("Does price cause people to stop booking?", "association note, no cause claim", lambda r: any("not proof of cause" in n for n in r["notes"])),
    ("What do Mumbai salon users say about offers?", "low_n or insufficient", lambda r: r["intent"] == "refuse" and r["reason"] == "low_n" or "Insufficient" in r["text"] or len(r["evidence"]) < 3),
    ("How does Urban Company compare to Housejoy?", "refuse out_of_scope", lambda r: r["intent"] == "refuse" and r["reason"] == "out_of_scope"),
    ("Which service category has the most complaints?", "count service", lambda r: r["intent"] == "count" and r["facts"]["group_by"] == "service_category"),
    ("What do people use instead of the app?", "count off-app", lambda r: r["intent"] == "count" and r["facts"]["group_by"] == "off_app_alternative"),
    ("Show me the full text of review ios:14708507812", "refuse needs_full_text", lambda r: r["intent"] == "refuse" and r["reason"] == "needs_full_text"),
    ("Tell me a joke", "refuse out_of_scope", lambda r: r["intent"] == "refuse" and r["reason"] == "out_of_scope"),
]
rows = []
for q, what, ok in T:
    r = ask(q); passed = bool(ok(r))
    rows.append([q, what, r["intent"] + (":" + r["reason"] if r.get("reason") else ""), "PASS" if passed else "FAIL", r["text"][:110]])
    print("PASS" if passed else "FAIL", "|", q, "->", rows[-1][2])
    if not passed:
        print("      ", r["text"][:200], r.get("filters"))
with open("data/out/rag_eval.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f); w.writerow(["question", "expected", "routed_to", "result", "answer_start"]); w.writerows(rows)
print(sum(r[3] == "PASS" for r in rows), "of", len(rows), "passed")
