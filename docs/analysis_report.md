# Analysis report: research activity and indicators

> Historical reference: the measurements below predate the scoring and graph correctness fixes.
> The 22,000/5,500-work network results came from the teammate's local samples and have not been independently
> reproduced. Fresh ingestion and report regeneration will replace these measurements after the app fixes.
> See [the new evaluation protocol](evaluation_protocol.md) for current method definitions.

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

## Topic network: within communities or across boundaries?

**Question.** Do rapidly developing topics emerge inside established research communities or across their boundaries, and does a topic's position in the network tell us anything about its later growth that growth itself does not?

**Network.** Topics are linked when OpenAlex assigns them to the same work (co-assignment), or when a work of one topic cites a work of another (citation; both works in the metadata sample). The figures below come from the local random sample of 22,000 works (2,000 per year, seed 42; `scripts/build_local_dataset.py`). A second, independent sample of 5,500 works (500 per year, seed 7) is used as a robustness check. The cloud release recomputes everything on its own metadata corpus. That corpus is selected in publication-date order, so its network is less representative than a random sample.

**Communities.**
- **Method.** Louvain clustering on in-field co-assignment links. A single Louvain run depends on its random seed: on this sample, agreement between seeds fell to ARI 0.64. The published grouping is therefore a consensus of 30 runs. Two topics are grouped when at least half of the runs put them together.
- **Names.** Communities are numbered by size and named after their hub, the member with the most links inside the community. The largest member is not used because it can sit on the community's edge: Metaheuristic Optimization, the largest topic of C1, is one example.
- **Result.** Co-assignment gives 5 communities:
  - C1 · Neural Networks and Applications, 40 topics (general machine learning, ethics, privacy, robotics);
  - C2 · Advanced Neural Network Applications, 29 topics (deep learning for vision and medical imaging);
  - C3 · Topic Modeling, 13 topics (language and speech);
  - C4 · Image Enhancement Techniques, 11 topics (image processing and synthesis);
  - C5 · Face recognition and analysis, 3 topics.
- **Unlinked topics.** Five topics have no in-field links in the sample.

**Stability.**
- **Main sample.** Linking works were dropped at random 20 times, keeping half each time. Across these resamples, the co-assignment grouping is reproduced at mean ARI 0.81.
  - The language and image-processing communities are nearly fixed.
  - 14 border topics keep fewer than 70% of their community mates and are marked in the explorer.
- **Smaller sample.** On the 5,500-work sample, agreement is lower (ARI 0.74, 25 border topics). The membership of C1 and C5 shifts noticeably.
- **Citation layer.** Communities from citations are not reproducible (ARI 0.43; about 900 in-sample citations) and are not interpreted.

**Attention moves between communities.** We compared each community's share of all papers in 2015–2017 with 2023–2025, using the complete yearly counts (membership fixed from the all-years network):

| Community | Change in share (percentage points) |
|---|---|
| C3 · language and speech | +2.7 |
| C1 · general ML, ethics and privacy | +2.5 |
| C5 · face recognition | −1.3 |
| C2 · deep learning for vision | −1.7 |
| C4 · image processing | −2.3 |

The direction of change for C2, C3 and C4 is the same on the second sample. The size of the C1 and C5 changes depends on their membership: +7.6 and −6.2 points on the second sample.

**Bridges.**
- **Measure.** *Participation* (0–1) is high when a topic's links spread over several communities.
- **Strongest bridges.** Generative Adversarial Networks and Image Synthesis (0.71) splits its links between C4 (37%) and C2 (35%). Adversarial Robustness in Machine Learning (0.71) and Advanced Clustering Algorithms Research (0.68) follow.
- **Top growers.** The 10 fastest-growing topics at the latest cutoff come from 4 of the 5 communities. They bridge about as much as other topics (median participation 0.39 vs 0.35; the explorer treats differences below 0.05 as negligible).
- **Conclusion.** Growing attention appears both inside established communities and across their boundaries. Bridging is not what distinguishes fast-growing topics.

**Historical test.**
- **Setup.** At each cutoff from 2020 to 2023, the network is rebuilt from works published up to that year. Eligible topics are then split into thirds. The outcome is the typical later change in share of the field: the next two years compared with the two years up to the cutoff, which is the same outcome as the indicator evaluation.

| Topics split by | Bottom third | Middle third | Top third |
|---|---|---|---|
| Publication growth | −26% | −13% | +14% |
| Community bridging | −10% | −12% | −5% |
| Betweenness | −11% | −8% | −9% |
| Links outside the field | −11% | −9% | −9% |

- **Thirds.** Growth produces a clear staircase: a 40-point gap between the top and bottom thirds. The network measures stay flat: gaps of 5 points or less.
- **Correlations.** Mean Spearman correlations with the later share change are 0.10 (participation), 0.03 (betweenness) and 0.03 (links outside the field), against about 0.79 for publication growth.
- **Partial correlations.** Given growth, they are −0.05, −0.01 and −0.00.
- **Second sample.** The participation partial is −0.16 on average, but its yearly values change sign (0.06, −0.18, −0.32, −0.20).
- **Rule for the explorer.** The explorer claims an effect only when it passes the threshold and has the same sign at every cutoff. It therefore reports "no consistent effect beyond growth" on both samples.

**Conclusion.** In this field and period, network position is descriptive: it shows how the field is organised and which topics connect communities. It does not forecast which topics gain attention beyond what publication growth already tells. The citation layer is too sparse in a random sample to support conclusions. A complete citation network would need the topics of referenced works outside the sample, which means many more API requests.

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

The system separates overall field expansion from topic share, exposes mathematical redundancy between growth indicators, and provides a reproducible comparison against subsequent publication attention. In short: measure topics against the field; recent growth is a useful early signal while volume and acceleration are not; topics form a small number of fairly stable research communities, attention is shifting from image processing and vision towards language and general machine learning, and network position is descriptive rather than predictive. Neither a high score nor favorable correlation demonstrates future scientific importance. Negative or unstable results remain valid findings.

## Provenance

- Dataset: `synevir-integration-20261208`.
- Analytical fingerprint: `20a3d0a68645041002c05284c1a528e38917ea9e3897d89ad82e0c6b40af4340`.
- Code fingerprint at analysis: `9807b59bf9302044d0ebd1400bd7176a73737b71b1b58131bb064655a0f5560a`.
- Validation: all required checks passed before publication.
- Source: [OpenAlex](https://openalex.org/), CC0; [topic definitions](https://help.openalex.org/data/topics/), [work attributes](https://help.openalex.org/data/works/attributes/).
- Runtime/architecture and extraction limitations are documented in this repository. Source data remains in the shared Databricks workspace.
