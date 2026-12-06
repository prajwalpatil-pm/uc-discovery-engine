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

from rag import ask, phrase  # noqa: E402

with t3:
    st.subheader("Ask the evidence")
    st.caption("Numbers are computed from the labelled table, not written by an AI. Every quote links to its source. "
               "It refuses what the data cannot answer (timing, churn rates, other companies).")
    st.session_state.setdefault("chat", [])
    ex = ["What is the main barrier among people who did not rebook?", "What do people say about AC technicians not showing up?",
          "Is no-show worse for cleaning than for AC?", "What percentage of customers churn within 90 days?"]
    cols = st.columns(len(ex))
    picked = next((e for c, e in zip(cols, ex) if c.button(e, key="ex" + e[:12])), None)
    use_ai = st.checkbox("Reword the answer with AI (uses the shared free quota; numbers stay computed)", value=False)
    q = st.chat_input("Ask about why customers do or do not book again") or picked
    if q and len(st.session_state["chat"]) < 24:
        res = ask(q)
        if use_ai and res["intent"] in ("count", "compare") and llm_allowed():
            try:
                from classify import get_key
                alt = phrase(q, res, get_key("GROQ_API_KEY"))
                if alt:
                    res["ai_text"] = alt; st.session_state["calls"] += 1; daily_counter()["n"] += 1
            except Exception:
                pass
        st.session_state["chat"].append((q, res))
    for qq, res in st.session_state["chat"]:
        with st.chat_message("user"):
            st.write(qq)
        with st.chat_message("assistant"):
            if res["intent"] == "refuse":
                st.warning(res["text"])
            else:
                st.write(res["text"])
                if res.get("ai_text"):
                    st.info("AI rewording (every number is filled in by code; the computed answer above is the one to trust): " + res["ai_text"])
            if res["filters"]:
                st.caption("Filters used: " + ", ".join(f"{k}={'/'.join(map(str, v))}" for k, v in res["filters"].items() if not k.startswith("__")))
            if res["intent"] == "count" and res["facts"]["table"]:
                st.dataframe(pd.DataFrame(res["facts"]["table"]).rename(columns={"share": "share %", "lo": "range low", "hi": "range high"}), hide_index=True)
            for tb in res.get("tables", []):
                st.markdown("**" + tb["title"] + "**")
                st.dataframe(pd.DataFrame(tb["rows"]), hide_index=True)
            for n in res.get("notes", []):
                st.caption(n)
            for i, e in enumerate(res.get("evidence", []), 1):
                st.write(f"**[{i}]** > {e['evidence_quote']}  \n{e['source']}, {e['date']}, {e['service_category']} {('[open original](' + e['url'] + ')') if e['url'] else ''}")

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
