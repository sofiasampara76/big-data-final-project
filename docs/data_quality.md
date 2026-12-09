# Data quality report

## Release under review

- Dataset: `synevir-release-20261209`
- Analytical fingerprint: `7ed8a95337e3dd3b8c80bf548ce3fd710d6f789a24a8dd0b6a51e5b8a144b194`
- Release verification: [release_verification.json](release_verification.json)
- Cloud run: [cloud_run.md](cloud_run.md)

The report separates the complete annual population panel from the bounded
metadata corpus. Metadata totals must not be used as population denominators.

## Complete population panel

The complete panel contains:

- 101 frozen topics;
- 1,111 topic-year rows;
- 1,994,697 qualifying publications;
- 11 publication years, 2015-2025;
- 95 eligible topics at the latest cutoff under the 100-publication threshold.

The population counts come from independent OpenAlex aggregate requests. One
primary topic contributes to each qualifying work. The field denominator is
reconciled independently for every year. Zero values are retained only when
the complete response for that year confirms the topic count.

Annual population counts in the published report are:

| Year | Publications |
|---:|---:|
| 2015 | 108,297 |
| 2016 | 114,543 |
| 2017 | 116,560 |
| 2018 | 133,200 |
| 2019 | 153,163 |
| 2020 | 160,482 |
| 2021 | 177,167 |
| 2022 | 186,452 |
| 2023 | 224,355 |
| 2024 | 274,194 |
| 2025 | 346,284 |

The panel is frozen to the published source snapshot. Later OpenAlex updates,
taxonomy changes, or source corrections require a new dataset ID.

## Bounded metadata corpus

The separate metadata corpus contains 100,000 valid work records. Each year
contributes 9,091 records except 2025, which contributes 9,090.

| Check | Result |
|---|---:|
| Valid metadata records | 100,000 |
| Records per year | 9,090-9,091 |
| Unique year coverage | 11 of 11 |
| Sampling seed | 42 |
| Sampling rule | Random within each year |
| Full-population representative? | No |

The corpus is suitable for bounded cleaning tests, publication examples,
entity counts, and partial co-assignment/citation-network analysis. It is not
used for annual population counts, field shares, ranking eligibility, or
historical outcomes.

## Work normalization

The Spark normalization and publication checks enforce:

- unique work IDs;
- non-null compact work IDs;
- configured publication years;
- allowed publication types;
- retraction filtering;
- complete panel reconciliation;
- valid topic assignments;
- primary-topic counting;
- bounded metadata coverage that does not exceed population coverage;
- duplicate edge removal;
- explicit quality flags for missing optional fields.

Repeated work IDs are deduplicated. Missing source values remain null and are
not silently converted to zeros or fabricated IDs.

## Citation quality

The graph uses 24,060 valid cross-topic citation links from the bounded metadata
corpus.

- Chronologically invalid future links excluded: 93;
- Self-topic links excluded;
- Citation weights reconciled against source works;
- References outside the collected corpus are represented only if they exist
  in the work set;
- Cumulative `cited_by_count` is not used as a historical feature.

Citation completeness is not assumed. Network strengths are metadata-corpus
weights and must not be interpreted as total field citation counts.

## Missing data and source limitations

- Complete-population author and institution counts are unknown and remain null.
- Known author/institution counts are available only for the bounded metadata
  corpus.
- OpenAlex topic assignments can change over time.
- Older records may contain missing or revised metadata.
- Retrieved `cited_by_count` is a current value at collection time.
- Citation coverage is incomplete outside the 100,000-work extraction.
- The panel's 2025 annual result is based on the current source snapshot.

## Rejections and completeness

The published release passed the configured completeness, reconciliation, and
table-contract checks. The current release artifact records validation as:

```json
{
  "analytical_tables": true,
  "complete_extraction": true,
  "reconciled_counts": true,
  "unique_work_ids": true,
  "valid_records": true
}
```

A failed or incomplete run must not replace the current published dataset.
Every new source snapshot should receive a new dataset ID and retain a
release manifest and analytical fingerprint.
