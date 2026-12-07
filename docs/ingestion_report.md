# OpenAlex ingestion report

- Retrieval date: 2026-12-07
- Scope: publication years 2015–2025
- OpenAlex subfields: S1702, S1707
- Matching corpus counts: reported separately for every completed year in
  the ingestion log
- Records collected: 100,000
- Parquet batches: 100
- Output: `data/raw/works_*.parquet`
- Status: completed
- Year distribution: 9,091 records for each year 2015–2024 and 9,090 for 2025
- Unique work IDs: 100,000
- Collected reference edges: 3,451,153
- Maximum references on one work: 923

## Limitations

- This is a bounded API extraction, not a full OpenAlex snapshot.
- Citation counts are current-at-retrieval values and must not be used as historical features.
- A work can have multiple topic assignments; topic data is preserved as a list.
- API coverage, topic assignments, and source metadata may change.
- Basic resumption avoids already-written Parquet batches and repeats only deduplicated work IDs.
