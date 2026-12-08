# Analysis report: research activity and indicators

## Question and data

Which interpretable indicators distinguish topic-specific growth from expansion in the surrounding field, and how do they relate to subsequent publication-share growth?

The frozen complete annual panel contains **101 topics**, **1,111 topic-year observations**, and **1,991,379 represented publications** in AI and computer vision, 2015–2025. Eligible types are articles, reviews, preprints, and conference papers, with currently retracted records excluded. Every publication contributes to one primary topic. The taxonomy and source filters are frozen for dataset `synevir-integration-20261208`. Population source completion: `2026-12-07T14:02:55.749737+00:00` (UTC).

A separate **100,000-record bounded metadata corpus** supports cleaning, publication examples, and reference exploration. Its records are selected in publication-date order under annual caps. It is not representative; its year-balanced totals never enter trend statistics, ranking eligibility, or evaluation outcomes.

## Publication activity

Qualifying annual publication counts change from **108,241** in 2015 to **345,447** in 2025, a **219.1%** increase. A topic can therefore increase in absolute volume while losing share. The explorer shows both measures against the same frozen population.

![Complete population publication counts](figures/population_trend.svg)

|   Year |   Publications |
|-------:|---------------:|
|   2015 |         108241 |
|   2016 |         114472 |
|   2017 |         116400 |
|   2018 |         133033 |
|   2019 |         152886 |
|   2020 |         160315 |
|   2021 |         176880 |
|   2022 |         186003 |
|   2023 |         224164 |
|   2024 |         273538 |
|   2025 |         345447 |

## Indicator definitions and latest comparison

For a cutoff year, publication growth is the log ratio of the most recent three-year total to the previous three-year total, adding one to each topic total. Relative growth subtracts the log growth of the complete surrounding field. Acceleration is the change between the slopes of annual log(1 + count) in those windows. Topics need six observed years and at least 100 recent publications. The composite averages three eligible-topic percentile ranks with equal weights; it is not a probability.

The following table gives the latest eligible topics ordered by relative growth. Values describe publication attention within this scope; they do not establish scientific quality, novelty, or eventual importance.

| topic_name                                          |   recent_count |   growth |   relative_growth |   acceleration |   composite |
|:----------------------------------------------------|---------------:|---------:|------------------:|---------------:|------------:|
| Law, AI, and Intellectual Property                  |           3561 |    1.455 |             0.978 |          0.741 |      99.649 |
| Artificial Intelligence Applications                |          15068 |    1.378 |             0.901 |          0.534 |      98.596 |
| Multimodal Machine Learning Applications            |          20963 |    1.238 |             0.761 |          0.236 |      91.579 |
| Ethics and Social Impacts of AI                     |          30666 |    1.086 |             0.609 |          0.406 |      95.789 |
| Psychiatry, Mental Health, Neuroscience             |           1773 |    1.026 |             0.549 |          0.825 |      97.193 |
| Generative Adversarial Networks and Image Synthesis |          22012 |    0.915 |             0.438 |          0.205 |      88.421 |
| Digital Media Forensic Detection                    |           7639 |    0.911 |             0.434 |          0.209 |      88.070 |
| Privacy-Preserving Technologies in Data             |          29897 |    0.884 |             0.407 |          0.037 |      69.123 |
| Topic Modeling                                      |          45771 |    0.860 |             0.383 |          0.277 |      89.825 |
| Brain Tumor Detection and Classification            |           9064 |    0.859 |             0.382 |          0.081 |      74.386 |

**A structural limitation:** absolute and relative log growth differ by the same field-growth constant for all topics at one cutoff. Their rankings are therefore identical under this shared denominator (verified in the latest output: `True`). Relative growth changes the zero-growth interpretation, not the ordering. It follows that the equal-weight composite effectively weights this growth ordering twice; agreement between these two components is not independent evidence. The composite is retained as the predefined descriptive comparison, with this limitation explicit.

## Declining topics and growth stability

The report exporter now includes latest-cutoff rankings of eligible topics with
negative relative growth, plus the most stable and most variable recent growth
trajectories. A negative relative-growth value means that a topic grew more
slowly than the selected field; it does not necessarily mean its absolute
publication count declined.

Stability is summarized by the standard deviation of the two year-to-year
changes in `log(1 + publication count)` in the latest three-year window. This
is a short-window descriptive measure, not a long-run volatility estimate.
The checked-in numerical report predates these additional rankings; regenerate
it from the published Databricks dataset with
`uv run python scripts/export_analysis_report.py --profile research-trends`.
The shared workspace data is not available in this local checkout, so no
topic-level decline or stability values are inferred from the bounded sample.

## Retrospective evaluation

Cutoffs are 2020, 2021, 2022, and 2023. Features use only publication years through the cutoff. Outcomes compare pooled share in the next two years with the final two observed years using the same one-publication smoothing. Current citation totals do not enter either features or eligibility. Methods are compared with current publication volume and publication growth alone. The 2023 cutoff is held out from methodological changes.

![Retrospective indicator evaluation](figures/historical_evaluation.svg)

Descriptive mean results across the four cutoffs, at the predefined threshold of 100 recent publications:

| method          |   spearman |   top_k_overlap |
|:----------------|-----------:|----------------:|
| growth          |      0.784 |           0.400 |
| relative_growth |      0.784 |           0.400 |
| composite       |      0.757 |           0.350 |
| volume          |      0.413 |           0.150 |
| acceleration    |     -0.090 |           0.225 |

Results at the 2023 holdout cutoff:

| method          |   eligible_topics |   k |   spearman |   top_k_overlap |   random_expected_overlap |
|:----------------|------------------:|----:|-----------:|----------------:|--------------------------:|
| growth          |                95 |  10 |      0.685 |           0.100 |                     0.105 |
| relative_growth |                95 |  10 |      0.685 |           0.100 |                     0.105 |
| composite       |                95 |  10 |      0.671 |           0.300 |                     0.105 |
| volume          |                95 |  10 |      0.328 |           0.200 |                     0.105 |
| acceleration    |                95 |  10 |     -0.054 |           0.400 |                     0.105 |

These comparisons are associations within one field/time range. Overlapping outcome windows are not independent experiments; averaging their correlations is descriptive, not a significance test. Methods should be assessed against the baselines and variation across cutoffs, rather than selecting a favorable single result.

## Sensitivity and quality

The composite was repeated at volume thresholds 50, 100, and 200. The table averages each measure across the same four cutoffs; changing eligible populations also changes the interpretation of top-k overlap.

|   threshold |   eligible_topics |   spearman |   top_k_overlap |
|------------:|------------------:|-----------:|----------------:|
|          50 |            95.000 |      0.757 |           0.350 |
|         100 |            95.000 |      0.757 |           0.350 |
|         200 |            93.250 |      0.761 |           0.350 |

All **100,000** metadata records were processed; **0** were rejected, and **0** duplicate work IDs were removed. **10,307** records lack a DOI and **14** lack a title. Missing DOIs/titles are flagged rather than causing otherwise valid works to disappear. Population author/institution totals remain unavailable; known entity counts from the bounded corpus are exposed separately.

## Limits and conclusions

This is a retrospective study under a current frozen taxonomy, not a reconstruction of historical OpenAlex snapshots. Present-day classifications, indexing coverage, corrections, publication types, current retraction restrictions, and source publication dates affect interpretation. Backdated records may appear in today's historical years. The bounded metadata corpus and its observed citation edges are incomplete and must not be interpreted as the full citation graph.

The system separates overall field expansion from topic share, exposes mathematical redundancy between growth indicators, and provides a reproducible comparison against subsequent publication attention. Neither a high score nor favorable correlation demonstrates future scientific importance. Negative or unstable results remain valid findings.

## Provenance

- Dataset: `synevir-integration-20261208`.
- Analytical fingerprint: `20a3d0a68645041002c05284c1a528e38917ea9e3897d89ad82e0c6b40af4340`.
- Code fingerprint at analysis: `9807b59bf9302044d0ebd1400bd7176a73737b71b1b58131bb064655a0f5560a`.
- Validation: all required checks passed before publication.
- Source: [OpenAlex](https://openalex.org/), CC0; [topic definitions](https://help.openalex.org/data/topics/), [work attributes](https://help.openalex.org/data/works/attributes/).
- Runtime/architecture and extraction limitations are documented in this repository. Source data remains in the shared Databricks workspace.
