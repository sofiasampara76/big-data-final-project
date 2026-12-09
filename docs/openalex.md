# OpenAlex access and collection decision

## Access test

Access was verified on 2026-12-07 using the OpenAlex Works API and the
project's contact email in the `mailto` parameter. A filtered query for
`topics.id:T12072` and `publication_year:2020` returned HTTP 200 and
`meta.count = 3,798`; a small 2025 Works query also returned HTTP 200 and
reported 14,690,685 matching works. Counts change as OpenAlex is updated.

Reproduce the check by setting `OPENALEX_MAILTO` in `.env` and running:

```powershell
python -m src.ingestion.sample --check
```

`mailto` identifies a contact, but OpenAlex's current API documentation says it
does **not** raise the anonymous API budget. Anonymous queries share a small
daily budget with other traffic from the same IP. A free API key raises the
budget and is required to follow cursor pagination past the first page. Keep
the key in `.env`; do not commit it.

Basic page-based pagination can retrieve at most the first 10,000 results per
query (`page * per_page <= 10,000`); `per_page=100` is the supported maximum.
It is sufficient for the 5,000-record development sample. Do not rely on the
deprecated legacy `per_page=200`.

## Collection approach

The initial development sample uses **filtered API extraction**: the selected
AI and computer-vision topic IDs, publication years 2015вЂ“2025, and a
deterministic per-year cap. This lets all team members start from the same
small fixture without downloading an entire discipline.

For the full collection, profile the number of records first. Use filtered API
requests for a bounded corpus, and an active API key for cursor paging if a
filter returns more than 10,000 records. If the planned extraction becomes a
large-scale or near-complete download, prefer the OpenAlex snapshot: OpenAlex
explicitly recommends the snapshot for bulk downloads and warns against
walking the full Works endpoint with cursor pagination. Record the chosen
scope, retrieval date, and any omitted records before analysis.

The sample generator requests only fields needed by downstream pipeline
prototypes: work ID, publication year/date, title, DOI, type, observed
`cited_by_count`, authorships, topics, and referenced works. Citation counts
are current-at-retrieval values, not historical observations; do not use them
as features in historical backtests.

## References

- [OpenAlex API authentication and limits](https://help.openalex.org/api/authentication/)
- [OpenAlex API paging](https://help.openalex.org/api/paging/)
- [OpenAlex data snapshot](https://help.openalex.org/access/snapshot/)

## Seeded cloud metadata selection

The production configuration uses `metadata_selection: random` and `sampling_seed: 42`. Each year requests its annual quota using `sample`, `seed`, and basic `page` pagination, with 100 records per page and no sort/cursor combination. Every quota is below the supported 10,000-record sampling limit. Data batches and checksummed commit markers are retained before advancing the next page. Source IDs must be unique within a year; inconsistent responses stop acquisition. The complete panel still comes from independent aggregates.

Reference: [OpenAlex query limits and sampling](https://help.openalex.org/api/llm-quick-reference/).
