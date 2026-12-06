"""Handlers for the eight discovery questions in the project brief. Same rules as rag.py: numbers computed in code,
unknowns stated, inference labelled as inference."""
import collections
import re

from rag import D, apply, count, wilson

KINDS = [("unmet", r"unmet need"),
         ("separate", r"separates?|what (is )?different|difference between customers|return from|who return"),
         ("differ", r"differ by|vary by|patterns differ|household type|first found"),
         ("outside", r"outside the app|neighbou?rs?|whatsapp|local provider"),
         ("turn_to", r"turn to|who or what"),
         ("own_words", r"own words|describe why"),
         ("decide", r"\bdecide|how do they know|when .{0,30}\bneeded?\b"),
         ("expect", r"\bexpect")]
THEMES = {"customer support and complaints": r"support|care|escalat|human|helpline|contact|response|callback|grievance|complaint|resolution|resolve|help centre",
          "punctuality and reliability": r"timely|punctual|arrival|on time|reliable|immediate|instant|reassign|promised",
          "warranty and repair follow-up": r"warranty|revisit|replacement|permanent|lasting|elimination|return policy|free revisit|follow.?up",
          "honest diagnosis and no upselling": r"honest|upsell|diagnos|quote|fair repair|clarity",
          "availability and slots": r"availab|slot|schedul|booking|same.?day|capacity|coverage|area",
          "services people wish existed": r"massage|waxing|car wash|garden|janitor|mover|odd job|hair|makeup|new service|female|smart lock|wifi|from another location|mould",
          "refunds and money": r"refund|money|compensat|reimburs|payment|advance|cancel",
          "quality and trained professionals": r"train|quality|skill|professional|consisten|experienc|vetted|supervis",
          "pricing and offers": r"price|pricing|cost|discount|offer|fee|cheaper|transparen|loyalty|subscription",
          "app features": r"\bapp\b|feature|track|setting|notification|reminder|\bbot\b|interface|reschedul",
          "safety and trust": r"safe|trust|verif|background|retaliat|fraud|privacy"}


def kind_of(q):
    return next((k for k, rx in KINDS if re.search(rx, q, re.I)), None)


def rows_of(table, **extra):
    return [{**t, **extra} for t in table]


def diverse(rows, key, per=2, cap=8):
    seen, out = collections.Counter(), []
    for r in sorted(rows, key=lambda r: -len(r["evidence_quote"])):
        if seen[r[key]] < per and len(r["evidence_quote"]) > 25:
            seen[r[key]] += 1; out.append(r)
    return out[:cap]


def share_tbl(table, label):
    return {"title": label, "rows": [{"value": t["value"], "posts": t["n"], "share %": t["share"], "range": f"{t['lo']}-{t['hi']}"} for t in table]}


def answer_brief(kind, q):
    notes = ["These are posters (mostly store reviewers), not all customers. Label agreement between two strong AI models is 61-92% by field."]
    res = {"intent": "brief", "kind": kind, "tables": [], "evidence": [], "filters": {}, "notes": notes}
    if kind == "expect":
        c = count("barrier_primary", {})
        res["text"] = (f"Nothing in the data records expectations directly, so this is an inference from what posters say went wrong: of {c['known_n']} posts naming a barrier, "
                       f"the unmet expectations most often are {c['table'][0]['value']} ({c['table'][0]['share']}%), {c['table'][1]['value']} ({c['table'][1]['share']}%) and {c['table'][2]['value']} ({c['table'][2]['share']}%).")
        res["tables"] = [share_tbl(c["table"], "What posters say went wrong (read as the expectation that was not met)")]
        res["evidence"] = diverse([r for r in D if r["barrier_primary"] in [t["value"] for t in c["table"][:3]]], "barrier_primary", 2, 6)
    elif kind == "decide":
        t = count("trigger_event", {}); r = count("repeat_trigger", {})
        i = next(x for x in t["table"] if x["value"] == "incident"); rt = next(x for x in t["table"] if x["value"] == "routine")
        res["text"] = (f"Of {t['known_n']} posts where it is clear, {i['n']} ({i['share']}%) were prompted by a specific incident and {rt['n']} ({rt['share']}%) by routine use. "
                       f"Why people needed a service again is stated in only {r['known_n']} of {r['base']} posts, so the 'when' is mostly not recorded.")
        res["tables"] = [share_tbl(t["table"], "What prompted the post"), share_tbl(r["table"], "Why they needed the service again (stated in few posts)")]
        res["evidence"] = diverse([x for x in D if x["trigger_event"] in ("routine",) or x["repeat_trigger"] in ("recurring_need", "problem_came_back")], "repeat_trigger", 2, 6)
        notes.append("Incident-driven posts are over-represented in public feedback, so the incident share overstates how often services start from a problem.")
    elif kind in ("turn_to", "outside"):
        o = count("off_app_alternative", {}); nr = count("off_app_alternative", {"rebook_platform": ["no"]})
        small = {x["value"]: x["n"] for x in o["table"]}
        res["text"] = (f"Only {o['known_n']} of {o['base']} posts name what they use instead. "
                       + ", ".join(f"{x['value']} ({x['n']})" for x in o["table"][:4]) + f". Neighbours or family appear in {small.get('neighbour_or_family', 0)} posts and WhatsApp or society groups in {small.get('whatsapp_or_society_group', 0)}, "
                       "so those channels barely appear in this data. Among posters who said they did not rebook, " + f"{nr['known_n']} name an alternative.")
        res["tables"] = [share_tbl(o["table"], "What posters use outside the app"), share_tbl(nr["table"], "Among those who did not rebook")]
        res["evidence"] = diverse([x for x in D if x["off_app_alternative"] in ("local_pro", "other_platform", "neighbour_or_family", "whatsapp_or_society_group")], "off_app_alternative", 2, 8)
        notes.append("This is a lower bound: anyone who switched without saying so is invisible.")
    elif kind == "own_words":
        y, n = [x for x in D if x["rebook_platform"] == "yes"], [x for x in D if x["rebook_platform"] == "no"]
        res["text"] = f"Here are posters in their own words: {len(y)} said they rebooked and {len(n)} said they did not. Quotes below are chosen to cover different reasons."
        res["tables"] = [share_tbl(count("barrier_primary", {"rebook_platform": ["no"]})["table"], "Main reason among those who did not rebook")]
        res["evidence"] = diverse(y, "service_category", 1, 4) + diverse(n, "barrier_primary", 1, 5)
    elif kind == "separate":
        Y, N = [r for r in D if r["rebook_platform"] == "yes"], [r for r in D if r["rebook_platform"] == "no"]
        out = []
        for f in ("trigger_event", "service_category", "barrier_primary", "source"):
            for v in sorted({r[f] for r in D} - {"unclear"}):
                a, b = sum(r[f] == v for r in Y), sum(r[f] == v for r in N)
                if a + b < 8:
                    continue
                la, ha = wilson(a, len(Y)); lb, hb = wilson(b, len(N))
                out.append({"field": f, "value": v, "rebooked %": round(100 * a / len(Y), 1), "did not rebook %": round(100 * b / len(N), 1),
                            "verdict": "differs" if (la > hb or lb > ha) else "cannot tell", "_d": abs(a / len(Y) - b / len(N))})
        out.sort(key=lambda r: -r["_d"]); top = out[:10]
        res["tables"] = [{"title": f"Posters who rebooked ({len(Y)}) vs did not ({len(N)})", "rows": [{k: v for k, v in r.items() if k != "_d"} for r in top]}]
        d = [r for r in top if r["verdict"] == "differs"]
        res["text"] = (f"Comparing {len(Y)} posters who rebooked with {len(N)} who did not. " +
                       (("They clearly differ on: " + "; ".join(f"{r['field']}={r['value']} ({r['rebooked %']}% vs {r['did not rebook %']}%)" for r in d[:4]) + ".") if d else "No difference is large enough to be sure of at this sample size.") +
                       " Everything else cannot be told apart given the ranges.")
        notes.append("Association only: it shows what posters mention together, not what makes someone return. Differences such as 'no barrier' or 'routine vs incident' partly follow from how posts are written (people who rebooked rarely describe a problem), and the Reddit gap reflects sample mix, so read them as description, not explanation.")
        res["evidence"] = diverse(Y, "service_category", 1, 3) + diverse(N, "barrier_primary", 1, 3)
    elif kind == "differ":
        rows = []
        for f, label in (("service_category", "service"), ("city", "city")):
            for v in sorted({r[f] for r in D} - {"unclear"}):
                g = [r for r in D if r[f] == v]; b = collections.Counter(r["barrier_primary"] for r in g if r["barrier_primary"] not in ("none", "unclear"))
                ry, rn = sum(r["rebook_platform"] == "yes" for r in g), sum(r["rebook_platform"] == "no" for r in g)
                rows.append({"dimension": label, "value": v, "posts": len(g), "top barrier": (f"{b.most_common(1)[0][0]} ({b.most_common(1)[0][1]})" if b else "-"),
                             "rebooked / did not": f"{ry} / {rn}"})
        cov = [{"dimension": d, "posts stating it": sum(r.get(d, "unclear") not in ("unclear", "") for r in D), "of": len(D)} for d in ("service_category", "city", "household", "tenure", "discovery_channel")]
        res["tables"] = [{"title": "Patterns by service category and city", "rows": rows}, {"title": "How often each dimension is stated at all", "rows": cov}]
        res["text"] = ("Service category and city can be compared (city mostly comes from the subreddit a post was in). Household type and how the customer first found Urban Company are almost never stated in public posts, "
                       "so this data cannot show patterns for them. See the coverage table.")
        notes.append("Counts per group are small; do not rank groups by a one- or two-post difference.")
    else:  # unmet
        U = [r for r in D if r["unmet_need"] not in ("unclear", "", "none")]
        bucket = collections.defaultdict(list)
        for r in U:
            th = next((t for t, rx in THEMES.items() if re.search(rx, r["unmet_need"], re.I)), "other")
            bucket[th].append(r)
        rows = [{"theme": t, "posts": len(v), "share of stated %": round(100 * len(v) / len(U), 1), "example": v[0]["unmet_need"]} for t, v in sorted(bucket.items(), key=lambda x: -len(x[1]))]
        res["tables"] = [{"title": f"Unmet needs stated in {len(U)} of {len(D)} posts, grouped into themes", "rows": rows}]
        res["text"] = (f"{len(U)} of {len(D)} posts state something missing. The most consistent themes are {rows[0]['theme']} ({rows[0]['posts']}), {rows[1]['theme']} ({rows[1]['posts']}) and {rows[2]['theme']} ({rows[2]['posts']}).")
        notes.append("Themes are grouped by keyword rules, so a post can land in the first matching theme only.")
        res["evidence"] = [max(v, key=lambda r: len(r["evidence_quote"])) for t, v in sorted(bucket.items(), key=lambda x: -len(x[1]))[:5]]
    return res
