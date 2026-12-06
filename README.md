# UC Discovery Engine

Public-data pipeline: collect -> clean -> LLM label -> score vs hand-labelled golden set -> analyse -> Streamlit demo.

Standard row format for every source: `id, source, date, text, rating, url, kind, query_or_sub, doc_type`
(`kind` = brand | need, `doc_type` = post | comment | review, ids prefixed e.g. `ios:123`, `rd:abc`).

Add a source: put a CSV with a `text` column in `inbox/`, or add one script in `sources/`.
Public data only. Never log in to or scrape Urban Company pages or the app.
