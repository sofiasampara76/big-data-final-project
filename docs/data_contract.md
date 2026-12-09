# Data contract

This document defines the shared processed-data interface for ingestion,
processing, analysis, networks, and the application. Cloud outputs are Delta
tables and SQL compatibility views in `workspace.default`, prefixed with
`research_trends_`. The original local collector still writes Parquet.
Column names use `snake_case`. IDs are OpenAlex IDs stored as their compact
suffixes (for example, `W123...` or `T456...`), not full API URLs.

## Conventions

- The initial corpus covers publication years in the inclusive range
  `2015–2025` and the selected Computer Science subfields configured in
  `config/config.yaml`.
- Each table is at the grain stated below. Primary keys must be unique.
- Every cloud output carries `dataset_id`; include it in the key when reading
  historical physical tables. Public compatibility views show only the latest
  validated, published dataset.
- The app reads graph tables through `research_trends_app_gold_topic_pairs`,
  `research_trends_app_gold_network_nodes`, `research_trends_app_gold_network_evaluation`,
  and `research_trends_app_gold_network_history`. These owner-rights views expose
  all published dataset IDs; each app query filters its pinned ID. Shared physical
  graph tables retain their original ownership, and the app needs SELECT only on
  the corresponding views.
- Population counts come from the complete annual panel. The bounded metadata
  corpus is separate and must not supply population trends or denominators.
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
| `year` | integer | Yes | Publication year; null if unavailable in raw data |
| `publication_date` | date | Yes | Full publication date when supplied |
| `title` | string | Yes | Work title |
| `doi` | string | Yes | DOI without changing its underlying identifier |
| `work_type` | string | Yes | OpenAlex work type |
| `cited_by_count` | integer | Yes | Cumulative count observed in the retrieved record |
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
| `is_primary` | boolean | Yes | Whether this assignment is the primary topic used for core counts |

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

One row per (`topic_id`, `year`) in the complete population panel. Primary
key: (`topic_id`, `year`).

| Column | Type | Null | Meaning |
|---|---|---:|---|
| `topic_id` | string | No | OpenAlex topic ID |
| `year` | integer | No | Publication year |
| `n_works` | integer | No | Complete in-scope works whose primary topic is this topic |
| `share_in_field` | float64 | No | `n_works` divided by all qualifying works in the two selected subfields that year |
| `n_authors` | integer | Yes | Null: complete-population author metadata has not been collected |
| `n_institutions` | integer | Yes | Null: complete-population institution metadata has not been collected |
| `counting_method` | string | No | `primary` |

Core topic counts are mutually exclusive because they use primary assignments.
Within the complete frozen scope, annual shares sum to one. Multiple assignments
are preserved in `work_topics` for exploratory work; counting all those rows
would define a different measure. `n_works = 0` is a measured zero only after
the year's aggregate responses have been checked for completeness. Missing
responses must not be synthesized as zero.

### `metadata_topic_year`

One row per primary (`topic_id`, `year`) in the bounded metadata corpus.
Columns are `dataset_id`, `topic_id`, `year`, `n_metadata_works`, `n_authors`,
and `n_institutions`. Entity counts mean distinct **known** IDs in this corpus.
These values are not complete-population totals. The record-selection strategy
and cap are stored in the run manifest and displayed in the explorer.

### `topic_scores`

One row per (`topic_id`, `cutoff_year`, `indicator`). Primary key:
(`topic_id`, `cutoff_year`, `indicator`).

| Column | Type | Null | Meaning |
|---|---|---:|---|
| `topic_id` | string | No | OpenAlex topic ID |
| `cutoff_year` | integer | No | Latest year permitted as input to the score |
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

## Review-fix analytical versions

For `relative-growth-v2`, `gold_indicators.rank` orders eligible topics by `relative_growth`, then topic ID.
Older releases retain their original composite rank. `primary_method` and `scoring_version` identify the new
definition. The existing `composite` remains the legacy three-percentile mean. `composite_candidate` adds the
exploratory 50/50 relative-growth–acceleration percentile mean and appears as an additional `topic_scores`
indicator. Null candidate values in older partitions do not receive ranks.

`gold_evaluation` adds `horizon`, `evaluation_set`, `evaluation_version`, `latest_cutoff`,
`random_overlap_lower` and `random_overlap_upper`. Consumers must select `evaluation_set='primary'`
for headline summaries; sensitivity rows compare horizons on common cutoffs. `holdout` is retained for
compatibility but false in new results. The random bounds describe uniform selection, not method uncertainty.

New network nodes include `stability_method`: `work_resampling` or `not_computed`. Unavailable stability is null.
`gold_network_evaluation.partial_status` distinguishes an available partial correlation from an unavailable one.
See [the protocol](evaluation_protocol.md) for rules and the transition to a fresh dataset ID.

## Topic network tables

These Gold tables come from the bounded metadata corpus (`silver_works`), so they
describe links among collected works only. They are not the complete OpenAlex
citation graph and their absolute weights reflect the corpus caps.

### `gold_topic_pairs`

One row per (`dataset_id`, `layer`, `source`, `target`, `year`).

| Column | Type | Meaning |
|---|---|---|
| `layer` | string | `co_assignment` (both topics assigned to one work; unordered, `source < target`) or `citation` (primary topic of a citing work → primary topic of a cited work, both in the corpus; directed) |
| `source`, `target` | string | OpenAlex topic IDs; links within one topic are excluded |
| `year` | integer | Publication year of the linking (citing) work |
| `works` | integer | Number of works (co-assignment) or distinct citing-cited work pairs (citation) |
| `source_in_scope`, `target_in_scope` | boolean | Whether the topic belongs to the frozen panel; co-assignment partners can lie outside it |
| `source_name`, `target_name` | string | Topic display names |

### `gold_network_nodes`

One row per (`dataset_id`, `layer`, `topic_id`) for every panel topic, using all years.

| Column | Type | Meaning |
|---|---|---|
| `degree`, `field_degree` | integer | Linked topics overall / within the panel |
| `strength` | double | Total link weight (volume-dependent; descriptive only) |
| `external_share` | double | Share of link weight to topics outside the panel; co-assignment only, null for citations |
| `community` | integer | Consensus Louvain community among panel topics (30 seeds, pairs grouped together in at least half the runs; 1 = largest) |
| `community_stability` | double | Mean share of the topic's community mates that stay with it when half of the linking works are dropped at random (20 samples); null for single-topic communities |
| `community_ari` | double | Mean adjusted Rand index between those half-sample groupings and the published one (same value for every row of a layer) |
| `participation` | double | 1 − Σ (weight to community / in-field weight)²; 0 = one community, higher = bridges communities; null without in-field links |
| `betweenness` | double | Normalized weighted betweenness within the panel (distance = 1 / weight) |

### `gold_network_history`

One row per (`dataset_id`, `cutoff`, `layer`, `topic_id`) for topics eligible at that historical cutoff: the rows behind `gold_network_evaluation`. The explorer splits them into thirds to show the historical test without correlations.

| Column | Type | Meaning |
|---|---|---|
| `cutoff`, `layer`, `topic_id` | integer, string, string | Historical cutoff, network layer, topic |
| `growth` | double | Publication growth at the cutoff (log ratio), as in `gold_indicators` |
| `outcome` | double | Later change in log share, as in the indicator evaluation |
| `participation`, `external_share`, `betweenness` | double | Network position from works published up to the cutoff (`external_share` null for citations) |

### `gold_network_evaluation`

One row per (`dataset_id`, `cutoff`, `layer`, `metric`). The network uses works
published up to the cutoff; eligibility and the outcome match `gold_evaluation`
at the default threshold. Columns: `topics`, `spearman_outcome`,
`spearman_growth`, `partial_given_growth` (rank partial correlation with the
outcome after accounting for publication growth), `linked_topics`, `status`.
