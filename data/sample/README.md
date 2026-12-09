# Development sample

`openalex_works_sample.jsonl.gz` contains 5,000 raw OpenAlex Works records.
The sample is stratified evenly by publication year across 2015–2025 and
filtered to eight selected AI and computer-vision topic IDs. Each line in the
gzip file is one JSON record.

This is a deterministic development fixture, not a random or representative
sample. Do not use it to calculate population-level counts, growth rates, or
historical citation metrics. It was retrieved on 2026-12-07; OpenAlex records,
topic assignments, and citation counts can change.

To recreate it, configure `OPENALEX_MAILTO` in `.env` and run
`python -m src.ingestion.sample --limit 5000`.
