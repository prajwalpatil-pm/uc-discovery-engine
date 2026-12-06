# Evidence Log: Urban Company Discovery Engine

Public data only. No Urban Company logged-in pages, app scraping, or crawlers. Row text and usernames are not published; only ids, labels and short quotes are.

## 1. Sources and volumes (Urban Company only)

| Source | How obtained | Rows kept | Sent to LLM (>= 40 chars) | Short, counted but not classified |
|---|---|---|---|---|
| App Store (iOS id 1032480595, India) | Apple public review feed, saved pages | 494 | 398 | 96 |
| Play Store (`com.urbanclap.urbanclap`, India, English) | `google-play-scraper`, newest 500 | 415 | 250 | 165 |
| Reddit (posts and comments naming Urban Company) | Saved PullPush archive, whole-word brand match | 1,293 | 1,162 | 131 |
| **Total** | | **2,202** | **1,810** | **392** |

Dedupe: by id and by text hash (2,416 collected, 2,202 kept). Time windows: App Store 16 Oct to 28 Nov 2026, Play Store 25 Nov to 5 Dec 2026 (newest-first feeds), Reddit Mar 2021 to Oct 2026.
Not used: Trustpilot and MouthShut (their robots rules forbid automated collection; manual paste via `inbox/` stays optional), YouTube (needs a key; optional).

## 2. How the two biases are handled

| Bias | What the engine does | Limit, stated plainly |
|---|---|---|
| Public posts over-represent bad experiences | Short rows are kept (not dropped), so happy one-liners stay in the counts. Star distribution is reported per store (`data/out/bias_baseline.csv`): 1-2 star share is 44% (App Store) and 42% (Play Store), 5-star 47% and 48%, so ratings are polarised, not just negative. Each post is tagged `trigger_event` (incident vs routine) and `reviewer_type`, so findings can be reported split by them and not as one pooled share. | **Measured for the Play Store:** the app's published overall ratings (about 2.16M) are 3.2% 1-2 star and 95.6% 4-5 star, while our 415-review sample is 41.5% 1-2 star and 53.3% 4-5 star, so the sample over-represents unhappy customers by roughly 13 times (`data/out/play_vs_published.csv`). Caveat: published figures are lifetime and our sample covers 10 days, so part of the gap may be a genuinely worse recent period. Most customers rate without writing, so text feedback is a small, self-selected slice. Not yet measured for the App Store. |
| Customers who never came back leave no trace | `rebook_platform`, `rebook_same_pro_offline` and `off_app_alternative` capture people who left but said so. Any silent-churn figure will be reported as a lower bound. | Nobody who left silently is observable. Need-based Reddit searches (people asking for a plumber without naming the company) were considered and not run. |

## 3. Golden set

- 20 items, seeded sample (seed 42): 6 App Store, 6 Play Store, 8 Reddit; store reviews half low-star and half high-star. 8 items frozen as a hold-out before any prompt tuning; prompt changes used only the other 12.
- **Labelling honesty:** the `relevant` field was labelled by hand. The other 13 fields were drafted by the AI assistant and then reviewed by the owner. In the saved file **0 of 260 cells were changed**, so agreement figures below compare two AI systems and are indicative, not an independent accuracy measure. Update this section after the owner's corrections.
- Model: `openai/gpt-oss-120b` via Groq (the first-choice `llama-3.3-70b` is not offered on this key). Free-tier limits seen: 1,000 requests/day, 8,000 tokens/minute.

| Field | v1 all 20 | v2 all 20 | v3 all 20 | v3 hold-out 8 |
|---|---|---|---|---|
| relevant | 50% | 75% | 80% (kappa 0.56) | 88% |
| reviewer_type | 85% | 80% | 90% (kappa 0.71) | 75% |
| rebook_platform | 65% | 50% | 65% (kappa 0.42) | 75% |
| barrier_primary | 55% | 60% | 85% (kappa 0.80) | 100% |
| trigger_event | 50% | 60% | 60% (kappa 0.23) | 62% |
| rebook_evidence | 75% | 70% | 75% (kappa 0.34) | 38% |

v1 = first prompt; v2 = relevance fix; v3 = v2 plus subreddit and thread-title context and city from subreddit. Tuning used only the 12 non-hold-out items; hold-out figures are therefore less optimistic than "all 20".
The five `city` mismatches in v3 are cases where the code read the city from the subreddit and the draft label said `unclear` because the labeller had not looked at the subreddit. The classifier is right there; the label sheet should be updated.
`rebook_platform` and `rebook_evidence` are the fields closest to the target metric and still the weakest (kappa 0.42 and 0.34). Sample size is 20, so each percentage moves by 5 points per item.

## 4. Corrections log (AI output rejected or changed, and why)

| # | What the AI did | Evidence | Fix |
|---|---|---|---|
| C1 | v1 marked clear first-hand reviews as `relevant=no` with high confidence while quoting them as evidence (10 of 20 disagreed with the label; examples `ios:14796289931`, `gp:2f4dd327...`, `gp:e26e0d55...`) | Quote present but relevant=no is self-contradictory | Rewrote the relevance question to count praise, bugs, availability, support and product issues as first-hand; added a check that rejects `relevant=no` with a quote. Relevance agreement 50% to 75%, hold-out too. |
| C2 | v2 first run failed 6 of 20 rows: correct "not relevant" Reddit posts were rejected because the model filled other fields | Error: other fields not `unclear` or empty `barriers` | Enforced in code: when `relevant=no`, other fields are set to `unclear` and only the quote rule is checked. 0 failures after. |
| C3 | Plan (not model output): drop texts under 40 chars | Short rows are often happy customers; dropping them would inflate the negative skew | Kept them in counts, skipped only the LLM call |
| C4 | Plan: build crawlers for the unreachable sources | Trustpilot robots `Disallow: /` and 403; MouthShut blocks AI crawlers | No crawler. Manual paste only, if terms allow. |
| C5 | Plan: ~95% of rows would be `unclear` for city, household, tenure, discovery channel | Golden set showed 100% agreement only because both sides said `unclear` | See section 5 |

Add your own corrections here after you edit `golden_human.xlsx`.

## 5. Always-unclear fields: what changed

- **City:** Reddit rows from city subreddits (1,061 of 1,293) get the city from the subreddit by code (`city_source=subreddit`). It is metadata, not a model guess. Store reviews have no location, so `unclear` stays honest there.
- **Service category and city for Reddit comments:** the model now also receives the subreddit and the thread title (taken from the permalink) as background. Quotes must still come from the comment text.
- **Household, tenure, discovery channel, off-app alternative, repeat trigger:** posts rarely say these. They are reported as descriptive, with a coverage figure (share of items where a value was found) in place of a kappa that only reflects both sides saying `unclear`.

## 6. Full labelling run (all 1,810 classifiable rows)

- **Labeller:** Claude Sonnet via 12 subagent batches of about 150 rows, same codebook and prompt (`data/claude_batches/PROMPT.md`, generated from `schema.py`). Every label passes the same validator as the Groq path (allowed values, exact-quote check, max 25 words). Result: **1,805 valid, 5 failed (0.3%)**, all failures being quotes that were not exact copies. Failed rows are counted, never hidden.
- **Why not the free Groq model alone:** on 45 test rows labelled by both, `gpt-oss-20b` matched Claude 90% on `relevant` but only 49% on `service_category` and `reviewer_type`, and failed validation on 13% of rows. Groq stays as a free first pass for new scans; Claude re-labels a 5% sample to monitor drift.
- **Cross-model reliability (Groq `gpt-oss-120b` v3 vs Claude, 123 overlapping rows):** relevant 79%, reviewer_type 75%, trigger_event 68%, service_category 61%, rebook_platform 67%, rebook_evidence 86%, barrier_primary 72%, off_app_alternative 89%, repeat_trigger 92%. Two strong models disagree on about a third of the rebooking and service labels, so those fields carry real uncertainty and are reported with intervals.
- **Relevance by source:** App Store 99% relevant (395 of 398), Play Store 97% (242 of 249), Reddit 38% (445 of 1,158). Most Reddit rows that name the brand are not first-hand customer experiences (deal posts, interview advice, general chatter).
- **Relevant items:** 1,082 in total, of which 122 explicitly say they did not rebook on the platform, 96 say they did, 19 intend to.

### Early findings (indicative; store reviews dominate and are complaint-skewed, star reweighting not yet applied)

| Barrier (primary) | Share of relevant | Share of "did not rebook" (n=122) |
|---|---|---|
| no_show_or_delay | 14.0% (CI 12.1-16.2) | 24.6% |
| quality | 12.8% (10.9-14.9) | 27.0% |
| price | 12.4% (10.6-14.5) | 13.9% |
| support_or_refund | 10.0% (8.3-11.9) | 18.0% |
| trust_or_safety | 7.2% (5.8-8.9) | 7.4% |
| app_hassle | 5.0% (3.8-6.5) | 3.3% |

Lower bounds on leakage (customers who left are mostly invisible): 13.7% of relevant items name an off-app alternative, rising to 34% (CI 27-43%) among those who say they did not rebook; only 0.5% say they rehired the same professional directly, which is a floor, not an estimate.

### Star-reweighting (Play Store only; the App Store publishes no star histogram)

Weights = published star share / our sample share (1-star 0.07, 5-star 1.8). Short unclassified reviews count as "no barrier". Each barrier touches 8-10% of reviews as sampled but only 1-2% once the star mix is matched to the published ratings (no_show_or_delay 9.6% to 1.6%, support_or_refund 9.4% to 1.6%, price 8.4% to 2.4%, quality 7.5% to 1.9%). Price moves from third to first, but counts are small (2 to 40 reviews per barrier), so the ordering is tentative. Caveat: the published ratings are lifetime and our sample covers 10 days; most raters leave no text, so text-based shares describe the people who write, not all customers (`data/out/play_barriers_reweighted.csv`).

## 7. Public demo

`app.py` (Streamlit): pipeline and bias tab, findings with bias toggles and an "argue against" view, "Ask the evidence" (keyword retrieval with citations, optional AI summary that must cite quotes or say "insufficient evidence"), "Try it live" (labels pasted text and checks the quote is really in it), and this log. Data file `data/app_data.csv` holds labels, short evidence quotes and citation fields only, never full post text. Live LLM calls: 5 per visitor, 300 per day, with a graceful fallback.

## 8. Evidence chatbot (RAG) design and test results

**Design (challenged by an independent review before building):**
- A rule-based router sends each question to `count`, `compare`, `search` or a named refusal. No AI is needed to route, so most turns cost no LLM call.
- **Numbers are computed by code from the labelled table**, never written by a model. Every count shows how many posts state the field and how many are `unclear` (the base), a 95% range, and the measured agreement between two models on that field. A "top" claim is withheld when the top two ranges overlap.
- Refusals: not_measurable (the data has no timing, so "within 90 days" and churn-rate questions cannot be answered; rebooking is unclear in 845 of 1,082 posts), out_of_scope (other companies, general questions), needs_full_text, low_n (fewer than 10 posts). Causal questions are answered as associations with an explicit note.
- Search: BM25 over evidence quotes and labels with a synonym map from everyday words to labels, and a character-trigram fallback for typos. No embedding model: 1,082 short quotes do not justify one, and the hosting tier has no room for it.
- Optional AI rewording writes only placeholders; the code fills the numbers and rejects any output containing a digit or a causal phrase. The computed answer is always shown first.
- Public data holds short evidence quotes, never full post text, so "show the full review" is refused.

**Tests (`rag_tests.py`, `data/out/rag_eval.csv`):** 13 questions covering counts, filters, search precision, a comparison that must say "cannot tell" when ranges overlap, and refusals. First run 10 of 13 passed; the three failures were router bugs (city and service-count questions routed wrongly, and a question matching only 6 posts was answered instead of refused). All 13 pass after fixing the router, not the tests.
**Generalisation check:** 8 questions not used in tuning exposed 3 further bugs (a "how many mention refunds" question answered with all barriers; a "what percentage of Reddit posts rebooked" question filtered on the answer and returned a trivial 100%; "which city" was unsupported). All fixed. A sample of this size is small, so expect further router misses on phrasings not yet seen. `unclear` is high for city (122 of 152 delay posts do not state a city), which the answers state.

### 8b. The eight discovery questions from the brief

Each now has a dedicated handler (`rag_brief.py`) instead of generic search, with the data limits stated in the answer: (1) expectations are read indirectly from what went wrong and labelled as inference; (2) incident vs routine is known for 795 of 1,082 posts, why someone needed a service again for only 166; (3, 5) 148 posts name an alternative (local professional 68, other platform 61, DIY 14), neighbours or family appear in 3 posts and WhatsApp or society groups in 2; (4) quotes from the 96 who rebooked and 122 who did not; (6) returners vs non-returners compared with ranges, with a caveat that some differences follow from how posts are written; (7) service and city compared, household type and discovery channel reported as almost never stated; (8) 528 posts state an unmet need, grouped into themes (customer support and complaints 106, availability and slots 79, punctuality and reliability 54, pricing and offers 47, quality and trained professionals 41, refunds 31). Test suite: 21 of 21 pass.
