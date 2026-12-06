"""Evidence Ledger: public demo of the Urban Company discovery engine (styled to the Stitch design system).
Reads precomputed tables; only 'Try it live' and the optional AI rewording call the LLM (5 per visitor, daily cap, fallback)."""
import html
import math

import pandas as pd
import streamlit as st

from rag import ask, phrase

st.set_page_config(page_title="Evidence Ledger", layout="wide")
D = pd.read_csv("data/app_data.csv", dtype=str, keep_default_na=False)
OUT = "data/out/"
BLUE, ORANGE = "#257DE0", "#F47230"
FIELD_NOTE = "Two strong AI models agree on only 61-79% of some labels, so read shares as ranges, not exact values."

st.markdown("""<style>
@import url('https://fonts.googleapis.com/css2?family=Instrument+Sans:wght@400;500;600&family=Spline+Sans+Mono:wght@400;500&display=swap');
html, body, .stApp, .stMarkdown, button, input, textarea, [data-baseweb] {font-family: 'Instrument Sans', sans-serif !important;}
.block-container {max-width: 1200px; padding-top: 2.2rem;}
h1 {font-size: 36px !important; font-weight: 600 !important; letter-spacing: -0.5px;}
h2, h3 {font-size: 22px !important; font-weight: 600 !important; letter-spacing: -0.2px;}
.mono {font-family: 'Spline Sans Mono', monospace; font-variant-numeric: tabular-nums;}
.slip {border: 1px solid #D9DDE2; background: #FFFFFF; border-radius: 4px; padding: 12px 16px; margin: 8px 0;}
.slip .q {font-size: 17px; line-height: 26px;}
.slip .meta {font-size: 13px; color: #5B5B5B; margin-top: 6px;}
.stamp {font-family: 'Spline Sans Mono', monospace; font-size: 13px; color: #1668C4;}
.badge {display: inline-flex; gap: 6px; align-items: center; padding: 2px 8px; border-radius: 4px; font-size: 13px; font-weight: 500;}
.b-ok {background: #ECFDF0; color: #067518;} .b-warn {background: #FEF8E6; color: #7A5400;} .b-bad {background: #FDECEC; color: #B42324;}
.note {border-left: 3px solid #FBB315; background: #FEF8E6; color: #7A5400; padding: 10px 14px; border-radius: 0 4px 4px 0; margin: 6px 0;}
.stat .n {font-family: 'Spline Sans Mono', monospace; font-size: 36px; font-weight: 500; letter-spacing: -0.5px;}
.stat .c {font-size: 14px; color: #5B5B5B; max-width: 36ch;}
.muted {color: #5B5B5B; font-size: 13px;}
.stButton > button {border-radius: 6px; border: 1px solid #D9DDE2; background: #FFFFFF; box-shadow: none;}
button[data-baseweb="tab"] {font-size: 15px; font-weight: 500;}
div[data-baseweb="tab-highlight"] {background-color: #1668C4 !important; height: 2px !important;}
[data-testid="stChatMessage"] {background: transparent; border-bottom: 1px solid #D9DDE2; border-radius: 0;}
footer {visibility: hidden;} #MainMenu {visibility: hidden;}
</style>""", unsafe_allow_html=True)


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
        rows.append({col: v, "posts": k, "share %": round(100 * k / n, 1), "95% range": f"{lo}-{hi}", "note": "Low sample" if k < 10 else ""})
    return pd.DataFrame(rows)


def slip(e, n=None):
    """Index slip: a hairline-bordered quote with ID stamp, source, date and link to the original."""
    link = f' · <a href="{html.escape(e["url"], quote=True)}" target="_blank">Open original</a>' if e.get("url") else ""
    num = f"[{n}] " if n else ""
    st.markdown(f'<div class="slip"><div class="q">{num}{html.escape(e["evidence_quote"])}</div>'
                f'<div class="meta"><span class="stamp">{html.escape(e["id"][:18])}</span> · {html.escape(e["source"])} · {html.escape(e["date"])}'
                f'{(" · " + html.escape(e["service_category"])) if e.get("service_category") not in (None, "", "unclear") else ""}{link}</div></div>',
                unsafe_allow_html=True)


def stat(number, caption):
    st.markdown(f'<div class="stat"><div class="n">{number}</div><div class="c">{caption}</div></div>', unsafe_allow_html=True)


@st.cache_resource
def daily_counter():
    return {"n": 0}


def llm_allowed():
    s = st.session_state; s.setdefault("calls", 0)
    return s["calls"] < 5 and daily_counter()["n"] < 300


st.title("Evidence Ledger")
st.markdown("Why do customers of Urban Company book a second time, or not? Public reviews and posts, labelled by AI, every quote checked against the original text. "
            "No logged-in pages, no crawlers, no full post text stored here.")
t3, t2, t1, t4, t5 = st.tabs(["Ask", "Findings", "Bias", "Try it live", "Evidence log"])

with t3:
    st.subheader("Ask the evidence")
    st.caption("Numbers are computed from the labelled table, not written by an AI. Every quote links to its source. "
               "It refuses what the data cannot answer: timing, churn rates, other companies.")
    st.session_state.setdefault("chat", [])
    ex = ["What is the main barrier among people who did not rebook?", "What unmet needs emerge consistently across conversations?",
          "What separates customers who return from customers who do not?", "What percentage of customers churn within 90 days?"]
    cols = st.columns(len(ex))
    picked = next((e for c, e in zip(cols, ex) if c.button(e, key="ex" + e[:14], use_container_width=True)), None)
    use_ai = st.checkbox("Reword the answer with AI (uses the shared free quota; numbers stay computed)", value=False)
    q = st.chat_input("Ask why customers do or do not book again") or picked
    if q and len(st.session_state["chat"]) < 24:
        res = ask(q)
        if use_ai and res["intent"] in ("count", "compare") and llm_allowed():
            try:
                from classify import get_key
                alt = phrase(q, res, get_key("GROQ_API_KEY"))
                if alt:
                    res["ai_text"] = alt; st.session_state["calls"] += 1; daily_counter()["n"] += 1
            except (Exception, SystemExit):  # AI rewording is optional: fall back silently to the computed answer
                pass
        st.session_state["chat"].append((q, res))
    for qq, res in st.session_state["chat"]:
        with st.chat_message("user"):
            st.write(qq)
        with st.chat_message("assistant"):
            if res["intent"] == "refuse":
                st.markdown(f'<div class="note"><span class="badge b-warn">▲ Cannot answer</span><br>{html.escape(res["text"])}</div>', unsafe_allow_html=True)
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
                slip(e, i)

with t2:
    st.subheader("Reasons that could stop a repeat booking")
    c1, c2 = st.columns(2)
    src = c1.multiselect("Source", sorted(D.source.unique()), default=list(D.source.unique()))
    trig = c2.multiselect("Type of post", ["incident", "routine", "unclear"], default=["incident", "routine", "unclear"],
                          help="incident = prompted by a specific event; routine = everyday use. Splitting them shows the complaint skew.")
    F = D[D.source.isin(src) & D.trigger_event.isin(trig)]
    st.markdown(f'<span class="mono">{len(F)}</span> relevant posts selected. <span class="muted">{FIELD_NOTE}</span>', unsafe_allow_html=True)
    st.dataframe(share_table(F, "barrier_primary"), hide_index=True)
    nr = F[F.rebook_platform == "no"]
    st.markdown(f"**Among the {len(nr)} who say they did not rebook on the platform**")
    st.dataframe(share_table(nr, "barrier_primary"), hide_index=True)
    st.subheader("Argue against it")
    st.caption("Pick a reason and see the quotes that point the other way.")
    opts = [x for x in F.barrier_primary.unique() if x not in ("none", "unclear")]
    if opts:
        b = st.selectbox("Reason", opts)
        for lab, df in (("Supports", F[F.barrier_primary == b].head(3)),
                        ("Pushes back: the poster rebooked and names no barrier", F[(F.rebook_platform == "yes") & (F.barrier_primary == "none")].head(3))):
            st.markdown("**" + lab + "**")
            for _, r in df.iterrows():
                slip(r.to_dict())

with t1:
    st.subheader("Bias 1: public posts over-represent bad experiences")
    a, b_ = st.columns(2)
    with a:
        stat("3%", "one or two stars in the Play Store's published ratings (about 2.16 million)")
    with b_:
        stat("42%", "one or two stars in our 415-review sample. It over-represents unhappy customers about 13 times.")
    pv = pd.read_csv(OUT + "play_vs_published.csv").set_index("stars")
    st.bar_chart(pv.rename(columns={"published_pct": "published ratings %", "our_sample_pct": "our sample %"}), color=[BLUE, ORANGE])
    st.markdown("**Barrier shares with and without correcting the star mix**")
    st.dataframe(pd.read_csv(OUT + "play_barriers_reweighted.csv"), hide_index=True)
    st.subheader("Bias 2: customers who never came back leave no trace")
    st.dataframe(pd.read_csv(OUT + "rebooking_lower_bounds.csv"), hide_index=True)
    st.caption("These are lower bounds. Anyone who left silently is invisible, so we report what leavers who spoke up said, and say so.")
    st.subheader("Sources and volumes")
    st.dataframe(pd.read_csv(OUT + "source_counts.csv"), hide_index=True)

with t4:
    st.subheader("Try it live")
    st.caption("Paste any review or post about Urban Company. The engine labels it and checks that its quote really appears in your text.")
    exs = {"Example: delay": "Technician came 3 hours late and the AC is still not cooling. Support just keeps saying wait. I will not book again.",
           "Example: happy repeat customer": "Been using UC for cleaning every month for two years. Reliable and the pros are polite."}
    pick = st.radio("Start from", ["My own text"] + list(exs), horizontal=True)
    text = st.text_area("Text", exs.get(pick, ""), height=120)
    if st.button("Label it", type="primary") and text.strip():
        if not llm_allowed():
            st.markdown('<div class="note"><span class="badge b-warn">▲ Limit reached</span><br>5 tries per visitor and a shared daily cap. Try the examples or come back later.</div>', unsafe_allow_html=True)
        else:
            from classify import get_key, label
            res = None
            if not get_key("GROQ_API_KEY"):
                st.markdown('<div class="note"><span class="badge b-warn">▲ Not available</span><br>Live labelling is not switched on in this deployment. The Ask, Findings and Bias tabs work without it.</div>', unsafe_allow_html=True)
            else:
                try:
                    with st.spinner("Labelling..."):
                        res = label([{"id": "live", "text": text[:900], "context": "", "query_or_sub": ""}])["live"]
                    st.session_state["calls"] += 1; daily_counter()["n"] += 1
                except (Exception, SystemExit):  # free-tier quota or network problem: never show a stack trace to a visitor
                    st.markdown('<div class="note"><span class="badge b-warn">▲ Busy</span><br>The free AI quota is used up right now. Try again in a minute, or use the other tabs.</div>', unsafe_allow_html=True)
            if res is None:
                pass
            elif res["status"] != "ok":
                st.markdown('<span class="badge b-bad">✕ Rejected</span> The engine could not produce a valid label for this text: ' + html.escape("; ".join(res.get("errors", []))), unsafe_allow_html=True)
            else:
                q_ok = res["relevant"] == "no" or " ".join(res["evidence_quote"].lower().split()) in " ".join(text.lower().split())
                st.markdown('<span class="badge b-ok">✓ Verified</span> Quote verified in the original text.' if q_ok else
                            '<span class="badge b-bad">✕ Rejected</span> The quote was not found in your text.', unsafe_allow_html=True)
                if res["relevant"] == "yes":
                    slip({"id": "your text", "evidence_quote": res["evidence_quote"], "source": "pasted", "date": "", "url": "", "service_category": res["service_category"]})
                st.json({k: v for k, v in res.items() if k not in ("status", "id")})

with t5:
    st.markdown(open("EVIDENCE_LOG.md", encoding="utf-8").read())
