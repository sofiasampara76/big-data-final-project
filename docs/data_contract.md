# Data contract

This document defines the shared processed-data interface for ingestion,
processing, analysis, networks, and the application. File format is Parquet;
column names use `snake_case`. IDs are OpenAlex IDs stored as their compact
suffixes (for example, `W123...` or `T456...`), not full API URLs.

## Conventions

- The initial corpus covers publication years in the inclusive range
  `2015–2025` and the selected Computer Science subfields configured in
  `config/config.yaml`.
- Each table is at the grain stated below. Primary keys must be unique.
- Missing source values remain null; do not silently replace unknown values
  with zero, an empty string, or a fabricated ID.
- The raw snapshot's retrieval date and the pipeline/config version should be
  recorded in dataset metadata or the run log. In particular,
  `cited_by_count` is a value observed at retrieval time, not a historical
  citation count.
- A work can have multiple topics. Use `work_topics` for that relationship;
  do not put a single topic on the `works` row.

## Tables

### `works`

One row per unique OpenAlex work included in the corpus.

| Column | Type | Null | Meaning |
|---|---|---:|---|
| `work_id` | string | No | OpenAlex work ID; primary key |
| `year` | int16 | Yes | Publication year; null if unavailable in raw data |
| `publication_date` | date | Yes | Full publication date when supplied |
| `title` | string | Yes | Work title |
| `doi` | string | Yes | DOI without changing its underlying identifier |
| `work_type` | string | Yes | OpenAlex work type |
| `cited_by_count` | int32 | Yes | Cumulative count observed in the retrieved record |
| `author_ids` | list[string] | No | Distinct OpenAlex author IDs; empty list if none |
| `institution_ids` | list[string] | No | Distinct OpenAlex institution IDs; empty list if none |

Records outside the configured year range or with an unavailable year may be
retained in raw data but are excluded from year-based processed analyses.

### `work_topics`

One row per work-topic assignment. Primary key: (`work_id`, `topic_id`).
`work_id` references `works.work_id`.

| Column | Type | Null | Meaning |
|---|---|---:|---|
| `work_id` | string | No | OpenAlex work ID |
| `topic_id` | string | No | OpenAlex topic ID |
| `topic_name` | string | Yes | Topic display name |
| `subfield_id` | string | Yes | Parent OpenAlex subfield ID |
| `subfield` | string | Yes | Parent subfield display name |
| `score` | float32 | Yes | Source topic-assignment score, if provided |

Scores retain the source meaning and scale; they are not assumed to be
probabilities. The processed table uses OpenAlex topic assignments for the MVP.

### `citations`

One row per directed citation edge observed in a retrieved work's references.
Primary key: (`citing_id`, `cited_id`). Both columns are OpenAlex work IDs.

| Column | Type | Null | Meaning |
|---|---|---:|---|
| `citing_id` | string | No | Work that cites another work |
| `cited_id` | string | No | Referenced work |

Deduplicate repeated edges. Keep references to works outside the collected
corpus; whether a referenced work is in `works` can be determined by a join.
Do not treat this as a complete citation graph unless collection coverage has
been verified.

### `topic_year`

One row per (`topic_id`, `year`) represented in the processed corpus. Primary
key: (`topic_id`, `year`).

| Column | Type | Null | Meaning |
|---|---|---:|---|
| `topic_id` | string | No | OpenAlex topic ID |
| `year` | int16 | No | Publication year |
| `n_works` | int32 | No | Distinct corpus works assigned to the topic |
| `share_in_field` | float64 | Yes | `n_works` divided by distinct in-scope works that year |
| `n_authors` | int32 | Yes | Distinct known authors on those works |
| `n_institutions` | int32 | Yes | Distinct known institutions on those works |

Topics are not mutually exclusive: a work may have several topic assignments,
so topic shares may sum to more than 1. `n_works = 0` is a measured zero;
null aggregate values mean the value could not be calculated from available
source data. Years with no corpus coverage must not be synthesized as zero.

### `topic_scores`

One row per (`topic_id`, `cutoff_year`, `indicator`). Primary key:
(`topic_id`, `cutoff_year`, `indicator`).

| Column | Type | Null | Meaning |
|---|---|---:|---|
| `topic_id` | string | No | OpenAlex topic ID |
| `cutoff_year` | int16 | No | Latest year permitted as input to the score |
| `indicator` | string | No | Stable indicator key, such as `recent_growth` |
| `value` | float64 | Yes | Indicator value calculated using data available by cutoff |
| `rank` | int32 | Yes | One-based rank within the same cutoff and indicator |

Indicator definitions, windows, direction, missing-data policy, and ranking
tie-break rules must be documented with the analysis. Historical scores must
not use information unavailable at their cutoff; present-day cumulative
`cited_by_count` is not a valid historical feature.

## Compatibility and change policy

If a schema change affects a column's name, type, grain, key, or meaning, update
this document and notify downstream owners in the same pull request. Additive
nullable columns are compatible when consumers can ignore unknown columns.
