"""Evidence chatbot core (no Streamlit). Routes a question to count / compare / search / refuse, computes every number in code,
and returns citable evidence. An LLM may only reword the answer around placeholders (see phrase())."""
import collections
import csv
import json
import math
import re
import urllib.request

D = list(csv.DictReader(open("data/app_data.csv", encoding="utf-8")))
# measured agreement between two strong models on 123 shared rows (EVIDENCE_LOG section 6)
AGREE = {"barrier_primary": 72, "rebook_platform": 67, "service_category": 61, "reviewer_type": 75, "trigger_event": 68,
         "off_app_alternative": 89, "repeat_trigger": 92, "source": 100}
BARRIER = {"no_show_or_delay": r"late|delay|no.?show|never came|didn.?t come|did not come|not show|waiting|waited|cancel|reschedul",
           "price": r"price|pric(e|ey)|expensive|cost|overpriced|charge[sd]?|extra money|cheap|rate",
           "quality": r"quality|poor work|bad work|damage|not clean|unclean|shoddy|unprofessional|careless",
           "support_or_refund": r"support|refund|customer care|customer service|complaint|no response|resolve|escalat",
           "trust_or_safety": r"trust|safe|cheat|fraud|scam|theft|stole|misbehav|harass",
           "app_hassle": r"\bapp\b|crash|bug|login|payment|\bcart\b|\botp\b|slot|not loading",
           "provider_changes": r"different (pro|professional|technician)|changed (pro|technician)|new technician",
           "took_offline": r"offline|directly|his number|outside the app"}
SERVICE = {"ac_appliance": r"\bac\b|air.?condition|fridge|refrigerator|washing machine|appliance|purifier|geyser|chimney|aquaguard",
           "cleaning": r"clean|maid|bathroom|kitchen|sofa|housekeep|instahelp",
           "plumbing": r"plumb|leak|\btap\b|pipe", "electrician": r"electric|wiring|\bfan\b|switch",
           "salon_beauty": r"salon|beauty|facial|haircut|massage|\bspa\b|waxing|makeup|manicure",
           "painting_carpentry": r"paint|carpent|furniture|wood", "pest_control": r"pest|cockroach|termite|bedbug"}
CITY = {"bengaluru": r"bangalore|bengaluru|blr", "mumbai": r"mumbai", "delhi_ncr": r"delhi|gurgaon|gurugram|noida|ncr",
        "hyderabad": r"hyderabad", "chennai": r"chennai", "pune": r"pune"}
SRC = {"appstore": r"app store|ios|iphone", "playstore": r"play store|android", "reddit": r"reddit"}
FIELD = [("city", r"which city|cities|\bcity\b"), ("service_category", r"categor|which service|what service|service type"),
         ("off_app_alternative", r"instead|alternative|outside|offline|other platform|local"),
         ("barrier_primary", r"barrier|reason|stop|why|blocker|problem|issue|complain|bother|frustrat"),
         ("rebook_platform", r"rebook|book again|repeat|return"),
         ("trigger_event", r"incident|routine"), ("source", r"source|which store|where")]
COUNT = re.compile(r"what (share|percent|percentage|proportion|%)|how many|\bcount\b|number of|most common|\btop\b|\bmain\b|biggest|largest|\brank|which (reason|barrier|service)|\bmost\b|\bleast\b|fewest|use instead|instead of|alternatives?|\d\s?%|%", re.I)
COMPARE = re.compile(r"\bvs\b|versus|compared|worse|better|more (than|often)|less (than|often)|higher|lower", re.I)
REFUSE = [("not_measurable", r"within \d+ ?days|90.?day|churn|retention|how long|how soon|average time|conversion|lifetime value"),
          ("needs_full_text", r"full (text|review)|exact (review|text)|who (wrote|posted)|username|\b(ios|gp|rd):[\w-]+"),
          ("out_of_scope", r"housejoy|nobroker|justdial|sulekha|snabbit|pronto|yes ?madam|competitor|weather|stock|recipe|salary|joke|capital of|poem")]
CAUSAL = re.compile(r"\bcause[sd]?\b|causal|lead to|drive[sd]? (them|people|customers)|effect of|impact of", re.I)
BAD_WORDS = re.compile(r"\bcauses?\b|\bcaused\b|churn rate|most customers|all customers|\bproves?\b", re.I)
REASON_TEXT = {
    "not_measurable": "This data cannot answer that. It has no record of when anyone booked or rebooked, so timing, 90-day and churn-rate questions are not measurable here.",
    "needs_full_text": "I only hold short evidence quotes with a link to the original, not full posts or author names. Open the link on a quote to read the original.",
    "out_of_scope": "That is outside this evidence base, which covers only public Urban Company reviews and posts. I cannot compare with other companies or answer general questions.",
    "low_n": "Fewer than 10 posts match, which is too few to say anything reliable."}
STOP = set("the a an and or of to in is it for on with was were this that i my we you they not but are be have has had at as by from what do does how people customers users say about".split())
tok = lambda s: [w for w in re.findall(r"[a-z]+", s.lower()) if w not in STOP]


def wilson(k, n):
    if not n:
        return 0.0, 0.0
    p, z = k / n, 1.96
    d = 1 + z * z / n; c = p + z * z / (2 * n); m = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return round(100 * (c - m) / d, 1), round(100 * (c + m) / d, 1)


def detect(q, table):
    return [v for v, rx in table.items() if re.search(rx, q, re.I)]


def filters_from(q):
    f = {}
    for field, table in (("service_category", SERVICE), ("city", CITY), ("source", SRC)):
        hit = detect(q, table)
        if hit:
            f[field] = hit
    if re.search(r"did not rebook|didn.?t rebook|never (booked|came) back|stopped booking|not rebook|left", q, re.I):
        f["rebook_platform"] = ["no"]
    elif re.search(r"\b(did|do) rebook|rebooked|book(ing)? again|repeat (customer|booking)|came back", q, re.I):
        f["rebook_platform"] = ["yes"]
    return f


def apply(rows, f):
    rows = [r for r in rows if all(r[k] in v for k, v in f.items() if not k.startswith("__"))]
    if f.get("__has_barrier"):  # "complaints about X" = posts that name a barrier
        rows = [r for r in rows if r["barrier_primary"] not in ("none", "unclear")]
    return rows


def route(q):
    for reason, rx in REFUSE:
        if re.search(rx, q, re.I):
            return {"intent": "refuse", "reason": reason}
    f = filters_from(q)
    bar = detect(q, BARRIER)
    if COMPARE.search(q) and len(f.get("service_category", [])) >= 2 and bar:
        return {"intent": "compare", "filters": {k: v for k, v in f.items() if k != "service_category"}, "barrier": bar[0], "groups": f["service_category"][:2]}
    if COUNT.search(q):
        gb = next((fld for fld, rx in FIELD if re.search(rx, q, re.I)), "barrier_primary")
        f.pop(gb, None)  # grouping by a field that is also filtered would give a trivial 100%
        target = None
        if bar and gb == "barrier_primary":
            target = bar[0]
        elif bar:
            f["barrier_primary"] = [bar[0]]
        elif gb != "barrier_primary" and re.search(r"complain|problem|issue", q, re.I):
            f["__has_barrier"] = [True]
        return {"intent": "count", "group_by": gb, "filters": f, "target": target}
    return {"intent": "search", "filters": f, "barrier_hint": bar}


def count(group_by, filters):
    rows = apply(D, filters)
    vals = [r[group_by] for r in rows]
    unclear = sum(v == "unclear" for v in vals)
    none = sum(v == "none" for v in vals) if group_by in ("barrier_primary", "off_app_alternative") else 0
    known = [v for v in vals if v not in ("unclear", "none")]
    c = collections.Counter(known); n = len(known)
    table = [{"value": v, "n": k, "share": round(100 * k / n, 1), "lo": wilson(k, n)[0], "hi": wilson(k, n)[1]} for v, k in c.most_common()]
    top = table[0] if table else {"value": "", "share": 0, "lo": 0, "hi": 0}
    second = table[1]["value"] if len(table) > 1 else ""
    return {"base": len(rows), "known_n": n, "unclear_n": unclear, "none_n": none, "table": table, "group_by": group_by,
            "filters": filters, "agree": AGREE.get(group_by), "top_value": top["value"], "top_share": top["share"],
            "top_lo": top["lo"], "top_hi": top["hi"], "second_value": second}


def compare(groups, barrier, filters):
    out = []
    for g in groups:
        rows = apply(D, {**filters, "service_category": [g]}); k = sum(r["barrier_primary"] == barrier for r in rows)
        out.append({"group": g, "k": k, "n": len(rows), "share": round(100 * k / len(rows), 1) if rows else 0, "lo": wilson(k, len(rows))[0], "hi": wilson(k, len(rows))[1]})
    a, b = out
    overlap = not (a["lo"] > b["hi"] or b["lo"] > a["hi"])
    return {"rows": out, "barrier": barrier, "overlap": overlap}


# ---- search: BM25 over quote + labels, synonym boost, trigram fallback ----
DOCS = [tok(" ".join([r["evidence_quote"], r["unmet_need"], r["context"], r["service_category"].replace("_", " "), r["barrier_primary"].replace("_", " ")])) for r in D]
DF = collections.Counter(w for d in DOCS for w in set(d))
AVG = sum(map(len, DOCS)) / len(DOCS)
tri = lambda s: {s[i:i + 3] for i in range(len(s) - 2)}
TRI = [tri(r["evidence_quote"].lower()) for r in D]


def search(q, filters, barrier_hint, k=8):
    pool = [i for i, r in enumerate(D) if all(r[f] in v for f, v in filters.items())]
    qt = tok(q) + [w for b in barrier_hint for w in b.split("_")]
    scored = []
    for i in pool:
        d = DOCS[i]; s = 0.0
        for w in set(qt):
            tf = d.count(w)
            if tf:
                idf = math.log(1 + (len(D) - DF[w] + 0.5) / (DF[w] + 0.5))
                s += idf * tf * 2.2 / (tf + 1.2 * (0.25 + 0.75 * len(d) / AVG))
        if D[i]["barrier_primary"] in barrier_hint:
            s += 2.0
        scored.append((s, i))
    if not any(s > 0 for s, _ in scored):  # typo / Hinglish fallback: character trigram overlap
        qg = tri(q.lower()); scored = [(len(qg & TRI[i]) / (len(qg | TRI[i]) or 1), i) for i in pool]
        scored = [(s, i) for s, i in scored if s > 0.08]
    top = sorted(((s, i) for s, i in scored if s > 0), reverse=True)[:k]
    return [{**D[i], "score": round(s, 2)} for s, i in top], len(pool)


def ask(q):
    """Return a result dict: intent, text (deterministic, safe), facts, evidence list, notes."""
    from rag_brief import answer_brief, kind_of  # lazy import: rag_brief imports this module
    r = route(q); notes = []
    if r["intent"] != "refuse" and kind_of(q):
        return answer_brief(kind_of(q), q)
    if CAUSAL.search(q):
        notes.append("These are associations between what posters mention, not proof of cause.")
    if r["intent"] == "refuse":
        return {"intent": "refuse", "reason": r["reason"], "text": REASON_TEXT[r["reason"]], "evidence": [], "notes": [], "filters": {}}
    if r["intent"] == "compare":
        c = compare(r["groups"], r["barrier"], r["filters"]); a, b = c["rows"]
        verdict = (f"The ranges overlap, so I cannot tell {a['group']} and {b['group']} apart on {r['barrier']}." if c["overlap"] else
                   f"{max(c['rows'], key=lambda x: x['share'])['group']} is higher on {r['barrier']}; the ranges do not overlap.")
        txt = f"{r['barrier']} as the main barrier: {a['group']} {a['share']}% ({a['k']} of {a['n']}, range {a['lo']}-{a['hi']}) vs {b['group']} {b['share']}% ({b['k']} of {b['n']}, range {b['lo']}-{b['hi']}). {verdict}"
        return {"intent": "compare", "text": txt, "facts": c, "evidence": [], "notes": notes, "filters": r["filters"]}
    if r["intent"] == "count":
        c = count(r["group_by"], r["filters"])
        if c["base"] < 10:
            return {"intent": "refuse", "reason": "low_n", "text": REASON_TEXT["low_n"] + f" (only {c['base']} match).", "evidence": [], "notes": [], "filters": r["filters"]}
        row = next((t for t in c["table"] if t["value"] == r.get("target")), None)
        if r.get("target"):
            k = row["n"] if row else 0
            lo, hi = (row["lo"], row["hi"]) if row else (0.0, wilson(0, c["known_n"])[1])
            txt = (f"{r['target']} is the main barrier in {k} of {c['known_n']} posts that name a barrier ({round(100 * k / c['known_n'], 1) if c['known_n'] else 0}%, range {lo}-{hi}). "
                   f"{c['unclear_n']} of {c['base']} posts do not say.")
        elif not c["table"]:
            txt = f"Of {c['base']} matching posts, none state a clear {r['group_by'].replace('_', ' ')}: {c['unclear_n']} do not say."
        else:
            t = c["table"][0]; txt = (f"Of {c['base']} matching posts, {c['known_n']} state a {r['group_by'].replace('_', ' ')} and {c['unclear_n']} do not say. "
                                       f"Most common: {t['value']} ({t['share']}%, range {t['lo']}-{t['hi']}).")
            if len(c["table"]) > 1 and c["table"][1]["hi"] >= t["lo"]:
                txt += f" {c['table'][1]['value']} is close behind and the ranges overlap, so the order is not certain."
            if c["none_n"]:
                txt += f" Another {c['none_n']} name no barrier."
        if c["agree"]:
            notes.append(f"Two strong AI models agree on this label only {c['agree']}% of the time on shared posts, so read these shares as ranges.")
        notes.append("These are posters (mostly store reviewers), not all customers.")
        return {"intent": "count", "text": txt, "facts": c, "evidence": [], "notes": notes, "filters": r["filters"]}
    ev, pool = search(q, r["filters"], r["barrier_hint"])
    if pool < 10:
        return {"intent": "refuse", "reason": "low_n", "text": REASON_TEXT["low_n"] + f" (only {pool} in scope).", "evidence": [], "notes": [], "filters": r["filters"]}
    if not ev:
        return {"intent": "search", "text": "Insufficient evidence: nothing in the data matches this question.", "evidence": [], "notes": [], "filters": r["filters"], "facts": {}}
    reasons = collections.Counter(e["barrier_primary"] for e in ev if e["barrier_primary"] not in ("unclear", "none"))
    txt = f"{len(ev)} closest posts out of {pool} in scope."
    if reasons:
        txt += " Reasons named among them: " + ", ".join(f"{v} ({k})" for v, k in reasons.most_common(3)) + "."
    if len(ev) < 3:
        notes.append("Very few matches: treat this as an anecdote, not a pattern.")
    return {"intent": "search", "text": txt, "evidence": ev, "notes": notes, "filters": r["filters"], "facts": {"matches": len(ev), "pool": pool}}


def phrase(question, res, key, model="openai/gpt-oss-20b", url="https://api.groq.com/openai/v1/chat/completions"):
    """Optional wording layer. The model sees only the computed facts and must write placeholders, never digits."""
    flat = {k: v for k, v in (res.get("facts") or {}).items() if isinstance(v, (int, float, str))}
    f = json.dumps(flat)
    body = json.dumps({"model": model, "max_tokens": 500, "reasoning_effort": "low", "messages": [
        {"role": "system", "content": "Write at most 3 plain sentences answering the question using ONLY the facts. Never write a digit or a literal value: refer to every number or name through a {placeholder} that is exactly one of these keys: " + ", ".join(flat) + ". Example: 'Most posters name {top_value} ({top_share}%).' Say 'posters', not 'customers'. Do not claim causes."},
        {"role": "user", "content": f"Question: {question}\nFacts: {f}"}]}).encode()
    h = {"Authorization": "Bearer " + key, "Content-Type": "application/json", "User-Agent": "discovery-engine/0.1"}
    t = json.load(urllib.request.urlopen(urllib.request.Request(url, data=body, headers=h), timeout=60))["choices"][0]["message"]["content"].strip()
    flat = {k: v for k, v in (res.get("facts") or {}).items() if isinstance(v, (int, float, str))}
    if re.search(r"\d", t) or BAD_WORDS.search(t):
        return None  # model leaked a number or an overclaim: caller falls back to the deterministic text
    try:
        return t.format_map(flat)
    except (KeyError, IndexError, ValueError):
        return None
