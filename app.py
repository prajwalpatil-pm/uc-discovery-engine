"""Evidence Court: public demo of the Urban Company discovery engine. Reads precomputed tables; only 'Try it live' and
'Summarise' call the LLM (5 calls per visitor, daily cap, graceful fallback)."""
import collections
import math
import re

import pandas as pd
import streamlit as st

st.set_page_config(page_title="UC Discovery Engine", layout="wide")
D = pd.read_csv("data/app_data.csv", dtype=str, keep_default_na=False)
OUT = "data/out/"
FIELD_NOTE = ("Reliability: two strong models agree on only 61-79% of service_category, rebook_platform and relevant, "
              "so treat shares as ranges, not exact values.")


def wilson(k, n):
    if n == 0:
        return 0, 0
    p, z = k / n, 1.96
    d = 1 + z * z / n; c = p + z * z / (2 * n); m = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return round(100 * (c - m) / d, 1), round(100 * (c + m) / d, 1)


def share_table(df, col, skip=("none", "unclear")):
    n = len(df); rows = []
    for v, k in df[col].value_counts().items():
        if v in skip:
            continue
        lo, hi = wilson(k, n)
        rows.append({col: v, "n": k, "share %": round(100 * k / n, 1), "95% range": f"{lo}-{hi}", "note": "low n" if k < 10 else ""})
    return pd.DataFrame(rows)


@st.cache_resource
def daily_counter():
    return {"n": 0}


def llm_allowed():
    s = st.session_state; s.setdefault("calls", 0)
    return s["calls"] < 5 and daily_counter()["n"] < 300


st.title("Urban Company discovery engine: what stops a second booking?")
st.caption("Public reviews and posts that name Urban Company, labelled by AI and checked against exact quotes. "
           "No logged-in pages, no crawlers, no full post text stored here.")
t1, t2, t3, t4, t5 = st.tabs(["1. How it works and the bias", "2. Findings", "3. Ask the evidence", "4. Try it live", "5. Evidence log"])

with t1:
    st.subheader("Sources and volumes")
    st.dataframe(pd.read_csv(OUT + "source_counts.csv"), hide_index=True)
    st.markdown("**Step by step:** collect public reviews and posts, remove duplicates, keep short rows in the counts, label each post with a "
                "fixed codebook, reject any label whose quote is not an exact copy of the text, then count.")
    st.subheader("Bias 1: public posts over-represent bad experiences")
    pv = pd.read_csv(OUT + "play_vs_published.csv").set_index("stars")
    st.bar_chart(pv.rename(columns={"published_pct": "published ratings %", "our_sample_pct": "our sample %"}))
    st.write("Our Play Store sample is about 42% one-or-two-star, against about 3% in the app's published ratings. "
             "Below, barrier shares with and without correcting the star mix:")
    st.dataframe(pd.read_csv(OUT + "play_barriers_reweighted.csv"), hide_index=True)
    st.subheader("Bias 2: customers who never came back leave no trace")
    st.dataframe(pd.read_csv(OUT + "rebooking_lower_bounds.csv"), hide_index=True)
    st.caption("These are lower bounds: anyone who left silently is invisible. We report what leavers who spoke up said, and say so.")

with t2:
    st.subheader("Opportunity board: reasons that could stop a repeat booking")
    c1, c2 = st.columns(2)
    src = c1.multiselect("Source", sorted(D.source.unique()), default=list(D.source.unique()))
    trig = c2.multiselect("Type of post", ["incident", "routine", "unclear"], default=["incident", "routine", "unclear"],
                          help="incident = prompted by a specific event; routine = everyday use. Split them to see the complaint skew.")
    F = D[D.source.isin(src) & D.trigger_event.isin(trig)]
    st.write(f"{len(F)} relevant posts selected. " + FIELD_NOTE)
    st.dataframe(share_table(F, "barrier_primary"), hide_index=True)
    nr = F[F.rebook_platform == "no"]
    st.markdown(f"**Among the {len(nr)} who say they did not rebook on the platform:**")
    st.dataframe(share_table(nr, "barrier_primary"), hide_index=True)
    st.markdown("**Argue against it:** pick a reason and see the strongest quotes that point the other way.")
    b = st.selectbox("Reason", [x for x in F.barrier_primary.unique() if x not in ("none", "unclear")])
    pro = F[F.barrier_primary == b].head(3)
    con = F[(F.rebook_platform == "yes") & (F.barrier_primary == "none")].head(3)
    for lab, df in (("Supports", pro), ("Pushes back (customer rebooked, no barrier)", con)):
        st.write(f"**{lab}**")
        for _, r in df.iterrows():
            st.write(f"> {r.evidence_quote}  \n{r.source}, {r.date} {('[link](' + r.url + ')') if r.url else ''}")

STOP = set("the a an and or of to in is it for on with was were this that i my we you they not but are be have has had at as by from".split())
tok = lambda s: [w for w in re.findall(r"[a-z]+", s.lower()) if w not in STOP]


@st.cache_data
def index():
    docs = [tok(" ".join([r.evidence_quote, r.unmet_need, r.context, r.service_category, r.barrier_primary])) for r in D.itertuples()]
    df = collections.Counter(w for d in docs for w in set(d))
    return docs, {w: math.log(len(docs) / c) for w, c in df.items()}


with t3:
    st.subheader("Ask the evidence")
    st.caption("Searches the quotes and labels, shows counts and citations. It cannot answer from anything outside the data.")
    q = st.text_input("Question", placeholder="e.g. why do customers stop booking AC service?")
    if q:
        docs, idf = index(); qt = tok(q)
        score = [sum(d.count(w) * idf.get(w, 0) for w in qt) / (1 + len(d) ** 0.5) for d in docs]
        top = D.assign(score=score).sort_values("score", ascending=False).head(30)
        top = top[top.score > 0]
        if top.empty:
            st.warning("Insufficient evidence: nothing in the data matches this question.")
        else:
            st.write(f"{len(top)} matching posts. Main reasons among them:")
            st.dataframe(share_table(top, "barrier_primary"), hide_index=True)
            for _, r in top.head(6).iterrows():
                st.write(f"> {r.evidence_quote}  \n{r.source}, {r.date}, {r.service_category} {('[link](' + r.url + ')') if r.url else ''}")
            if st.button("Summarise with AI (uses a shared free quota)") and llm_allowed():
                from classify import MODEL, URL, get_key
                import json, urllib.request
                ctx = "\n".join(f"[{i}] {r.evidence_quote}" for i, (_, r) in enumerate(top.head(10).iterrows(), 1))
                body = json.dumps({"model": MODEL, "max_tokens": 600, "reasoning_effort": "low", "messages": [
                    {"role": "system", "content": "Answer ONLY from the numbered quotes. Cite as [n]. If they do not answer the question, say 'insufficient evidence'."},
                    {"role": "user", "content": f"Question: {q}\nQuotes:\n{ctx}"}]}).encode()
                try:
                    h = {"Authorization": "Bearer " + get_key("GROQ_API_KEY"), "Content-Type": "application/json", "User-Agent": "discovery-engine/0.1"}
                    st.info(json.load(urllib.request.urlopen(urllib.request.Request(URL, data=body, headers=h), timeout=60))["choices"][0]["message"]["content"])
                    st.session_state["calls"] += 1; daily_counter()["n"] += 1
                except Exception:
                    st.warning("AI summary unavailable right now (free quota). The matching quotes above are the evidence.")

with t4:
    st.subheader("Try it live")
    st.caption("Paste any review or post about Urban Company. The engine labels it and checks that its quote really appears in your text.")
    ex = {"Example: delay": "Technician came 3 hours late and the AC is still not cooling. Support just keeps saying wait. I will not book again.",
          "Example: happy repeat": "Been using UC for cleaning every month for two years. Reliable and the pros are polite."}
    pick = st.radio("Start from", ["(my own text)"] + list(ex), horizontal=True)
    text = st.text_area("Text", ex.get(pick, ""), height=120)
    if st.button("Label it") and text.strip():
        if not llm_allowed():
            st.warning("Live labelling limit reached. Try the examples or come back later.")
        else:
            from classify import check, label
            res = label([{"id": "live", "text": text[:900], "context": "", "query_or_sub": ""}])["live"]
            st.session_state["calls"] += 1; daily_counter()["n"] += 1
            if res["status"] != "ok":
                st.error("The engine could not produce a valid label for this text: " + "; ".join(res.get("errors", [])))
            else:
                q_ok = res["relevant"] == "no" or " ".join(res["evidence_quote"].lower().split()) in " ".join(text.lower().split())
                st.success("Quote check passed: the evidence quote appears in your text." if q_ok else "Quote check FAILED: rejected.")
                st.json({k: v for k, v in res.items() if k not in ("status", "id")})

with t5:
    st.markdown(open("EVIDENCE_LOG.md", encoding="utf-8").read())
