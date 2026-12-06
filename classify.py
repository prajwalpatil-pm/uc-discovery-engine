"""Phase 4. Label rows with the LLM (batched, validated, resumable).
  python classify.py --ids data/golden_ids.txt --out data/golden_ai_v1.jsonl   (golden rows only)
  python classify.py --max 240 --out data/labelled.jsonl                       (next 240 unlabelled rows)
"""
import argparse
import csv
import json
import random
import re
import time
import urllib.error
import urllib.request

from config import get_key
from schema import FIELDS, FREE, UNCLEAR

MODEL = "openai/gpt-oss-20b"  # 120b silently drops items in big batches (7 of 20 returned); 20b returns all, ~2x faster
URL = "https://api.groq.com/openai/v1/chat/completions"
BATCH, TEXT_CAP, TPM = 15, 700, 8000
SUB_CITY = {"bangalore": "bengaluru", "hyderabad": "hyderabad", "delhi": "delhi_ncr", "gurgaon": "delhi_ncr", "noida": "delhi_ncr",
            "mumbai": "mumbai", "chennai": "chennai", "pune": "pune"}  # city subreddits: city is metadata, not a guess


def system_prompt():
    spec = "\n".join(f'- {k}: {q} One of: {" | ".join(v)}' for k, (q, v) in FIELDS.items() if k != "barrier_primary")
    return f"""You code public posts and reviews about Urban Company (India home services). Reply with JSON only: {{"items":[...]}}, one object per input item, copying its "id".
Rules: use only the allowed values. Use "{UNCLEAR}" when the text does not say; never guess. If relevant is "no", every other enum field must be "{UNCLEAR}" (rebook_evidence "none").
Fields:
{spec}
- barriers: list of up to 2 of: {" | ".join(FIELDS["barrier_primary"][1])}. First is the primary barrier.
- unmet_need: {FREE["unmet_need"]}
- evidence_quote: {FREE["evidence_quote"]}. Must be copied word for word from the text.
- confidence: high | med | low
"context" (subreddit and thread title) is background only: use it to work out service_category and city, but evidence_quote must still come from "text".
rebook_platform=yes only if the writer says they booked again or are a repeat customer. Praise alone is not rebooking evidence."""


def norm(s):
    return " ".join(s.lower().split())


def check(item, text):
    """Return list of problems for one labelled item (empty = valid)."""
    bad = []
    if item.get("relevant") == "no":  # other fields are overwritten with unclear by label(); only the quote rule applies
        return ["relevant=no but an evidence_quote was given: if the text has evidence it is relevant"] if item.get("evidence_quote") else []
    for k, (_, allowed) in FIELDS.items():
        if k == "barrier_primary":
            continue
        if item.get(k) not in allowed:
            bad.append(f"{k}={item.get(k)!r} not allowed")
    b = item.get("barriers")
    if not (isinstance(b, list) and 1 <= len(b) <= 2 and all(x in FIELDS["barrier_primary"][1] for x in b)):
        bad.append("barriers must be a list of 1-2 allowed values")
    q = item.get("evidence_quote", "")
    if item.get("relevant") == "yes":
        if not q or norm(q) not in norm(text) or len(q.split()) > 25:
            bad.append("evidence_quote must be an exact substring of the text, max 25 words")
    return bad


def call(batch, note=""):
    msg = [{"role": "system", "content": system_prompt() + note},
           {"role": "user", "content": json.dumps([{"id": r["id"], "text": r["text"][:TEXT_CAP], "context": r.get("context", "")[:80]} for r in batch], ensure_ascii=False)}]
    body = json.dumps({"model": MODEL, "messages": msg, "temperature": 0, "max_tokens": 5000,
                       "reasoning_effort": "low", "response_format": {"type": "json_object"}}).encode()
    hdr = {"Authorization": "Bearer " + get_key("GROQ_API_KEY"), "Content-Type": "application/json", "User-Agent": "discovery-engine/0.1"}
    for attempt in range(5):
        try:
            r = urllib.request.urlopen(urllib.request.Request(URL, data=body, headers=hdr), timeout=120)
            j = json.load(r)
            left = int(r.headers.get("x-ratelimit-remaining-tokens", 0))
            if left < j["usage"]["total_tokens"] * 1.3:  # token bucket nearly empty: wait for it to refill, else go straight on
                time.sleep(j["usage"]["total_tokens"] / (TPM / 60) * 0.8)
            return json.loads(j["choices"][0]["message"]["content"]).get("items", [])
        except urllib.error.HTTPError as e:
            if e.code == 429:
                wait = float(e.headers.get("retry-after", 30))
                if wait > 600:
                    raise SystemExit(f"Daily limit reached (retry in {wait:.0f}s). Re-run later; progress is saved.")
                time.sleep(wait + 1)
            else:
                raise SystemExit(f"HTTP {e.code}: {e.read()[:300]}")
        except (json.JSONDecodeError, KeyError):
            return []  # malformed reply: caller re-queues
    return []


def label(batch):
    """Label a batch; items that fail validation are retried once in a smaller batch, then marked failed."""
    out, pending = {}, {r["id"]: r for r in batch}
    note, errors = "", {}
    for attempt in range(2):
        todo = list(pending.values())
        size = BATCH if attempt == 0 else 6
        for i in range(0, len(todo), size):
            chunk = todo[i:i + size]
            for it in call(chunk, note):
                r = pending.get(it.get("id"))
                if r is None:
                    continue
                problems = check(it, r["text"])
                if problems:
                    errors[r["id"]] = problems
                else:
                    if it["relevant"] == "no":  # enforce in code, not by asking the model
                        it = {**it, **{k: UNCLEAR for k in FIELDS}, "relevant": "no", "rebook_evidence": "none", "barriers": [UNCLEAR]}
                    if it["city"] == UNCLEAR and r.get("query_or_sub", "").lower() in SUB_CITY:
                        it = {**it, "city": SUB_CITY[r["query_or_sub"].lower()], "city_source": "subreddit"}
                    out[r["id"]] = {**it, "status": "ok"}; pending.pop(r["id"])
        note = "\nYour previous answer had errors for some ids. Fix them: " + json.dumps(errors)[:1500]
    for rid in pending:
        out[rid] = {"id": rid, "status": "failed", "errors": errors.get(rid, ["missing from reply"])}
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ids"); ap.add_argument("--out", default="data/labelled.jsonl")
    ap.add_argument("--max", type=int, default=240); ap.add_argument("--tag", default="v1")
    a = ap.parse_args()
    rows = [r for r in csv.DictReader(open("data/clean.csv", encoding="utf-8")) if r["classify"] == "yes"]
    if a.ids:
        want = set(open(a.ids).read().split()); rows = [r for r in rows if r["id"] in want]
    try:
        done = {json.loads(l)["id"] for l in open(a.out, encoding="utf-8")}
    except FileNotFoundError:
        done = set()
    rows = [r for r in rows if r["id"] not in done]
    if not a.ids:
        random.Random(7).shuffle(rows)  # fixed seed: any stopping point is a fair mix of sources
    rows = rows[: a.max]
    print(f"{len(rows)} rows to label -> {a.out}")
    for i in range(0, len(rows), BATCH):
        res = label(rows[i:i + BATCH])
        with open(a.out, "a", encoding="utf-8") as f:
            for rid, v in res.items():
                f.write(json.dumps({**v, "model": MODEL, "tag": a.tag}, ensure_ascii=False) + "\n")
        print(f"  {i + len(res)}/{len(rows)}  failed so far in this batch: {sum(v['status'] != 'ok' for v in res.values())}")


if __name__ == "__main__":
    main()
