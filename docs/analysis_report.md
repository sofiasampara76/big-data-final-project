# Analysis report: research activity and indicators

## Question and data

Which interpretable indicators distinguish topic-specific growth from expansion in the surrounding field, and how do they relate to subsequent publication-share growth?

The frozen complete annual panel contains **101 topics**, **1,111 topic-year observations**, and **1,994,697 represented publications** in AI and computer vision, 2015–2025. Eligible types are articles, reviews, preprints, and conference papers, with currently retracted records excluded. Every publication contributes to one primary topic. The taxonomy and source filters are frozen for dataset `synevir-release-20261209`. Population source completion: `2026-12-09T13:04:54.089898+00:00` (UTC).

A separate **100,000-record bounded metadata corpus** supports cleaning, publication examples, and reference exploration. Its records are selected randomly within each year using seed 42 under annual caps. It is not representative; its year-balanced totals never enter trend statistics, ranking eligibility, or evaluation outcomes.

## Publication activity

Qualifying annual publication counts change from **108,297** in 2015 to **346,284** in 2025, a **219.8%** increase. A topic can therefore increase in absolute volume while losing share. The explorer shows both measures against the same frozen population.

![Complete population publication counts](figures/population_trend.svg)

|   Year |   Publications |
|-------:|---------------:|
|   2015 |         108297 |
|   2016 |         114543 |
|   2017 |         116560 |
|   2018 |         133200 |
|   2019 |         153163 |
|   2020 |         160482 |
|   2021 |         177167 |
|   2022 |         186452 |
|   2023 |         224355 |
|   2024 |         274194 |
|   2025 |         346284 |

## Indicator definitions and latest comparison

For a cutoff year, publication growth is the log ratio of the most recent three-year total to the previous three-year total, adding one to each topic total. Relative growth subtracts the log growth of the complete surrounding field. Acceleration is the change between the slopes of annual log(1 + count) in those windows. Topics need six observed years and at least 100 recent publications. Relative growth is the primary ranking. The legacy composite averages three percentiles and duplicates the growth ordering. The exploratory 50/50 candidate averages relative-growth and acceleration percentiles; neither score is a probability.

The following table gives the latest eligible topics ordered by relative growth. `share` is each topic's share in the selected field in the cutoff year. Values describe publication attention within this scope; they do not establish scientific quality, novelty, or eventual importance.

| topic_name                                          |   recent_count |   share |   growth |   relative_growth |   acceleration |   growth_variability |   composite |
|:----------------------------------------------------|---------------:|--------:|---------:|------------------:|---------------:|---------------------:|------------:|
| Law, AI, and Intellectual Property                  |           3655 |   0.006 |    1.468 |             0.991 |          0.717 |                0.059 |      99.649 |
| Artificial Intelligence Applications                |          15109 |   0.022 |    1.379 |             0.901 |          0.530 |                0.059 |      98.596 |
| Multimodal Machine Learning Applications            |          20984 |   0.031 |    1.239 |             0.761 |          0.235 |                0.054 |      91.579 |
| Ethics and Social Impacts of AI                     |          30824 |   0.047 |    1.088 |             0.610 |          0.403 |                0.095 |      95.789 |
| Psychiatry, Mental Health, Neuroscience             |           1769 |   0.004 |    1.022 |             0.545 |          0.827 |                0.613 |      97.193 |
| Generative Adversarial Networks and Image Synthesis |          22065 |   0.029 |    0.915 |             0.438 |          0.204 |                0.009 |      88.421 |
| Digital Media Forensic Detection                    |           7653 |   0.010 |    0.908 |             0.430 |          0.208 |                0.016 |      88.070 |
| Privacy-Preserving Technologies in Data             |          29957 |   0.038 |    0.885 |             0.408 |          0.037 |                0.002 |      68.772 |
| Topic Modeling                                      |          45848 |   0.061 |    0.861 |             0.383 |          0.275 |                0.063 |      89.474 |
| Brain Tumor Detection and Classification            |           9065 |   0.011 |    0.858 |             0.381 |          0.081 |                0.032 |      74.386 |

**A structural limitation:** absolute and relative log growth differ by the same field-growth constant for all topics at one cutoff. Their rankings are therefore identical under this shared denominator (verified in the latest output: `True`). Relative growth changes the zero-growth interpretation, not the ordering. It follows that the equal-weight composite effectively weights this growth ordering twice; agreement between these two components is not independent evidence. The composite is retained as a legacy comparison. The exploratory 50/50 candidate is evaluated separately; relative growth remains the primary ranking.

## Declining topics and growth stability

The table below ranks eligible topics with negative relative growth, from the largest decline. A negative value means the topic's publication growth lagged the selected field over the same six-year comparison window; it does not necessarily mean its absolute publication count fell.

| topic_name                                         |   recent_count |   share |   growth |   relative_growth |   acceleration |   growth_variability |   composite |
|:---------------------------------------------------|---------------:|--------:|---------:|------------------:|---------------:|---------------------:|------------:|
| Face and Expression Recognition                    |           2552 |   0.002 |   -0.384 |            -0.861 |          0.008 |                0.006 |       4.561 |
| Image Retrieval and Classification Techniques      |           3181 |   0.003 |   -0.294 |            -0.771 |          0.128 |                0.112 |      20.702 |
| Artificial Immune Systems Applications             |            371 |   0.000 |   -0.267 |            -0.745 |          0.276 |                0.374 |      30.877 |
| Digital Image Processing Techniques                |            491 |   0.001 |   -0.266 |            -0.744 |          0.024 |                0.185 |       8.421 |
| Cognitive Science and Mapping                      |            482 |   0.000 |   -0.207 |            -0.684 |          0.236 |                0.088 |      30.175 |
| Machine Learning and ELM                           |           1113 |   0.001 |   -0.194 |            -0.672 |          0.060 |                0.019 |      15.439 |
| Advanced Computational Techniques and Applications |            366 |   0.000 |   -0.128 |            -0.605 |          0.312 |                0.271 |      34.386 |
| Constraint Satisfaction and Optimization           |           1058 |   0.001 |   -0.112 |            -0.590 |          0.240 |                0.108 |      32.632 |
| Semantic Web and Ontologies                        |           6933 |   0.007 |   -0.087 |            -0.564 |          0.154 |                0.071 |      29.474 |
| Image and Object Detection Techniques              |           1262 |   0.001 |   -0.066 |            -0.543 |          0.045 |                0.013 |      16.842 |

Growth stability is summarized as the standard deviation of the two year-to-year changes in log(1 + publication count) within the latest three-year window. Lower values indicate a more even recent trajectory; higher values indicate more variable year-to-year changes. Since the window contains only two annual changes, this is a descriptive signal rather than a reliable long-run volatility estimate.

Most stable eligible topics:

| topic_name                                         |   recent_count |   share |   growth |   relative_growth |   acceleration |   growth_variability |   composite |
|:---------------------------------------------------|---------------:|--------:|---------:|------------------:|---------------:|---------------------:|------------:|
| AI in cancer detection                             |          24375 |   0.030 |    0.720 |             0.243 |          0.077 |                0.000 |      71.930 |
| Advanced Clustering Algorithms Research            |           7611 |   0.008 |    0.072 |            -0.406 |          0.127 |                0.001 |      32.982 |
| Imbalanced Data Classification Techniques          |           8302 |   0.011 |    0.709 |             0.231 |          0.227 |                0.001 |      83.509 |
| Privacy-Preserving Technologies in Data            |          29957 |   0.038 |    0.885 |             0.408 |          0.037 |                0.002 |      68.772 |
| Visual Attention and Saliency Detection            |           2680 |   0.003 |    0.113 |            -0.364 |          0.018 |                0.002 |      26.667 |
| Domain Adaptation and Few-Shot Learning            |          19586 |   0.021 |    0.589 |             0.112 |         -0.152 |                0.003 |      53.684 |
| Metaheuristic Optimization Algorithms Research     |          17771 |   0.019 |    0.157 |            -0.320 |          0.047 |                0.003 |      36.140 |
| Target Tracking and Data Fusion in Sensor Networks |           5509 |   0.006 |    0.121 |            -0.356 |          0.146 |                0.004 |      44.912 |
| Face and Expression Recognition                    |           2552 |   0.002 |   -0.384 |            -0.861 |          0.008 |                0.006 |       4.561 |
| Advanced Data Compression Techniques               |           3963 |   0.004 |    0.208 |            -0.269 |          0.162 |                0.006 |      54.035 |

Most variable eligible topics:

| topic_name                                         |   recent_count |   share |   growth |   relative_growth |   acceleration |   growth_variability |   composite |
|:---------------------------------------------------|---------------:|--------:|---------:|------------------:|---------------:|---------------------:|------------:|
| Psychiatry, Mental Health, Neuroscience            |           1769 |   0.004 |    1.022 |             0.545 |          0.827 |                0.613 |      97.193 |
| Cognitive Computing and Networks                   |            780 |   0.001 |    0.228 |            -0.250 |          0.512 |                0.448 |      63.158 |
| Diverse Interdisciplinary Research Studies         |            252 |   0.000 |    0.271 |            -0.207 |          0.364 |                0.393 |      64.211 |
| Artificial Immune Systems Applications             |            371 |   0.000 |   -0.267 |            -0.745 |          0.276 |                0.374 |      30.877 |
| Advanced Computational Techniques and Applications |            366 |   0.000 |   -0.128 |            -0.605 |          0.312 |                0.271 |      34.386 |
| Digital Image Processing Techniques                |            491 |   0.001 |   -0.266 |            -0.744 |          0.024 |                0.185 |       8.421 |
| Multi-Agent Systems and Negotiation                |           3074 |   0.004 |    0.245 |            -0.233 |          0.411 |                0.183 |      63.860 |
| Intelligent Tutoring Systems and Adaptive Learning |           6959 |   0.010 |    0.686 |             0.209 |          0.465 |                0.177 |      88.772 |
| Image Processing and 3D Reconstruction             |            734 |   0.001 |    0.408 |            -0.070 |          0.301 |                0.152 |      71.930 |
| Mathematical Control Systems and Analysis          |            163 |   0.000 |    0.109 |            -0.368 |          0.148 |                0.145 |      41.754 |

## Retrospective evaluation

Cutoffs are 2020, 2021, 2022, and 2023. Features use only publication years through the cutoff. Outcomes compare pooled share in the next two years with the final two observed years using the same one-publication smoothing. Current citation totals do not enter either features or eligibility. Methods are compared with current publication volume and publication growth alone. All inspected cutoffs are retrospective; the latest cutoff is a diagnostic comparison.

![Retrospective indicator evaluation](figures/historical_evaluation.svg)

Descriptive mean results across the four cutoffs, at the predefined threshold of 100 recent publications:

| method              |   spearman |   top_k_overlap |
|:--------------------|-----------:|----------------:|
| relative_growth     |      0.788 |           0.400 |
| growth              |      0.788 |           0.400 |
| composite           |      0.761 |           0.350 |
| composite_candidate |      0.582 |           0.275 |
| volume              |      0.413 |           0.150 |
| acceleration        |     -0.083 |           0.225 |

Results at the latest retrospective cutoff (2023):

| method              |   eligible_topics |   k |   spearman |   top_k_overlap |   random_expected_overlap |
|:--------------------|------------------:|----:|-----------:|----------------:|--------------------------:|
| growth              |                95 |  10 |      0.686 |           0.100 |                     0.105 |
| relative_growth     |                95 |  10 |      0.686 |           0.100 |                     0.105 |
| composite           |                95 |  10 |      0.677 |           0.300 |                     0.105 |
| composite_candidate |                95 |  10 |      0.535 |           0.300 |                     0.105 |
| volume              |                95 |  10 |      0.330 |           0.200 |                     0.105 |
| acceleration        |                95 |  10 |     -0.029 |           0.400 |                     0.105 |

These comparisons are associations within one field/time range. Overlapping outcome windows are not independent experiments; averaging their correlations is descriptive, not a significance test. Methods should be assessed against the baselines and variation across cutoffs, rather than selecting a favorable single result.

## Topic network: communities and later growth


Dataset: `synevir-release-20261209`. Links use 100,000 retained metadata works. Selection: random; seed: 42. Annual quotas form a stratified sample; the citation graph includes only references whose two works were collected.

### co_assignment

Communities use consensus Louvain (30 seeds). Mean ARI under 20 whole-work half samples: **0.872**. A citation survives a resample only if both endpoints survive.

| label                                           |   topics |
|:------------------------------------------------|---------:|
| C1 · Neural Networks and Applications (+36)     |       37 |
| C2 · Advanced Neural Network Applications (+29) |       30 |
| C3 · Topic Modeling (+16)                       |       17 |
| C4 · Image Enhancement Techniques (+9)          |       10 |
| C5 · Face recognition and analysis (+1)         |        2 |
| Not linked to other topics                      |        5 |

The split is **stable** (when half of the linking papers are dropped at random, the grouping agrees with this one at ARI 0.87; 1 = identical). 10 topics sit on community borders and switch group in many of those samples; the map draws them as hollow rings.

Highest observed participation:

| topic_name                                          |   participation |   betweenness |
|:----------------------------------------------------|----------------:|--------------:|
| Face and Expression Recognition                     |           0.721 |         0.033 |
| Generative Adversarial Networks and Image Synthesis |           0.717 |         0.049 |
| Adversarial Robustness in Machine Learning          |           0.709 |         0.005 |
| Face recognition and analysis                       |           0.699 |         0.043 |
| Advanced Clustering Algorithms Research             |           0.685 |         0.021 |

Historical associations (each cutoff shown separately):

|   cutoff | metric         |   topics |   spearman_outcome |   partial_given_growth | partial_status   |
|---------:|:---------------|---------:|-------------------:|-----------------------:|:-----------------|
|     2020 | participation  |       95 |              0.150 |                 -0.038 | ok               |
|     2020 | external_share |       95 |             -0.028 |                 -0.098 | ok               |
|     2020 | betweenness    |       95 |              0.084 |                  0.150 | ok               |
|     2021 | participation  |       95 |              0.174 |                  0.014 | ok               |
|     2021 | external_share |       95 |             -0.032 |                 -0.119 | ok               |
|     2021 | betweenness    |       95 |              0.036 |                  0.006 | ok               |
|     2022 | participation  |       95 |              0.142 |                 -0.058 | ok               |
|     2022 | external_share |       95 |              0.019 |                 -0.012 | ok               |
|     2022 | betweenness    |       95 |              0.060 |                 -0.027 | ok               |
|     2023 | participation  |       95 |              0.157 |                 -0.019 | ok               |
|     2023 | external_share |       95 |              0.127 |                  0.170 | ok               |
|     2023 | betweenness    |       95 |              0.040 |                 -0.047 | ok               |

**Community bridging:** At usable historical cutoffs (2020, 2021, 2022, 2023) topics were split into thirds without splitting tied values. Sorted by **publication growth**, the top third later changed its share by +14% and the bottom third by -26% — a gap of 40 points. Sorted by **community bridging**, the gap is +6 points (-7% vs -13%): it barely separates future winners from losers.

**Betweenness:** Insufficient variation to form three groups without splitting tied values.

**Links outside the field:** At usable historical cutoffs (2020, 2021, 2022, 2023) topics were split into thirds without splitting tied values. Sorted by **publication growth**, the top third later changed its share by +14% and the bottom third by -26% — a gap of 40 points. Sorted by **links outside the field**, the gap is +2 points (-8% vs -10%): it barely separates future winners from losers.

Community attention uses fixed all-years membership and complete annual counts.

| community_label                                 |   change_pp |
|:------------------------------------------------|------------:|
| C4 · Image Enhancement Techniques (+9)          |      -2.171 |
| C5 · Face recognition and analysis (+1)         |      -2.013 |
| C2 · Advanced Neural Network Applications (+29) |      -1.790 |
| C1 · Neural Networks and Applications (+36)     |       2.899 |
| C3 · Topic Modeling (+16)                       |       3.075 |

### citation

Communities use consensus Louvain (30 seeds). Mean ARI under 20 whole-work half samples: **0.572**. A citation survives a resample only if both endpoints survive.

| label                                                          |   topics |
|:---------------------------------------------------------------|---------:|
| C1 · Advanced Neural Network Applications (+30)                |       31 |
| C2 · Adversarial Robustness in Machine Learning (+27)          |       28 |
| C3 · Topic Modeling (+18)                                      |       19 |
| C4 · Generative Adversarial Networks and Image Synthesis (+11) |       12 |
| C5 · Face recognition and analysis (+4)                        |        5 |
| Not linked to other topics                                     |        6 |

The split is **not reproducible** in this sample, so treat these communities as a rough picture only (when half of the linking papers are dropped at random, the grouping agrees with this one at ARI 0.57; 1 = identical). 44 topics sit on community borders and switch group in many of those samples; the map draws them as hollow rings.

Highest observed participation:

| topic_name                                          |   participation |   betweenness |
|:----------------------------------------------------|----------------:|--------------:|
| Bayesian Methods and Mixture Models                 |           0.774 |         0.000 |
| Advanced Clustering Algorithms Research             |           0.757 |         0.001 |
| Generative Adversarial Networks and Image Synthesis |           0.740 |         0.090 |
| Emotion and Mood Recognition                        |           0.728 |         0.001 |
| Machine Learning and Data Classification            |           0.723 |         0.000 |

Historical associations (each cutoff shown separately):

|   cutoff | metric        |   topics |   spearman_outcome |   partial_given_growth | partial_status   |
|---------:|:--------------|---------:|-------------------:|-----------------------:|:-----------------|
|     2020 | participation |       94 |              0.134 |                 -0.102 | ok               |
|     2020 | betweenness   |       95 |              0.199 |                  0.225 | ok               |
|     2021 | participation |       95 |              0.173 |                 -0.110 | ok               |
|     2021 | betweenness   |       95 |              0.184 |                  0.123 | ok               |
|     2022 | participation |       95 |              0.134 |                 -0.192 | ok               |
|     2022 | betweenness   |       95 |              0.109 |                 -0.040 | ok               |
|     2023 | participation |       95 |              0.178 |                 -0.018 | ok               |
|     2023 | betweenness   |       95 |              0.094 |                 -0.056 | ok               |

**Community bridging:** At usable historical cutoffs (2020, 2021, 2022, 2023) topics were split into thirds without splitting tied values. Sorted by **publication growth**, the top third later changed its share by +14% and the bottom third by -26% — a gap of 40 points. Sorted by **community bridging**, the gap is +9 points (-5% vs -14%): it barely separates future winners from losers.

**Betweenness:** Insufficient variation to form three groups without splitting tied values.

Community attention uses fixed all-years membership and complete annual counts.

| community_label                                                |   change_pp |
|:---------------------------------------------------------------|------------:|
| C5 · Face recognition and analysis (+4)                        |      -2.987 |
| C1 · Advanced Neural Network Applications (+30)                |      -2.155 |
| C4 · Generative Adversarial Networks and Image Synthesis (+11) |      -2.124 |
| C3 · Topic Modeling (+18)                                      |       0.753 |
| C2 · Adversarial Robustness in Machine Learning (+27)          |       6.524 |

These are descriptive retrospective associations, not a trained forecasting model or significance tests. Missing estimates are unavailable evidence. Sampling and incomplete citation coverage limit interpretation.


## Outcome-horizon sensitivity

These horizons use common feasible cutoffs; these rows are separate from the primary evaluation.

|                            |   spearman |   top_k_overlap |
|:---------------------------|-----------:|----------------:|
| (1, 'acceleration')        |     -0.138 |           0.133 |
| (1, 'composite')           |      0.631 |           0.300 |
| (1, 'composite_candidate') |      0.446 |           0.233 |
| (1, 'growth')              |      0.678 |           0.367 |
| (1, 'relative_growth')     |      0.678 |           0.367 |
| (1, 'volume')              |      0.389 |           0.133 |
| (2, 'acceleration')        |     -0.102 |           0.167 |
| (2, 'composite')           |      0.790 |           0.367 |
| (2, 'composite_candidate') |      0.598 |           0.267 |
| (2, 'growth')              |      0.821 |           0.500 |
| (2, 'relative_growth')     |      0.821 |           0.500 |
| (2, 'volume')              |      0.440 |           0.133 |
| (3, 'acceleration')        |     -0.115 |           0.200 |
| (3, 'composite')           |      0.819 |           0.333 |
| (3, 'composite_candidate') |      0.612 |           0.267 |
| (3, 'growth')              |      0.859 |           0.533 |
| (3, 'relative_growth')     |      0.859 |           0.533 |
| (3, 'volume')              |      0.404 |           0.133 |

## Sensitivity and quality

The composite was repeated at volume thresholds 50, 100, and 200. The table averages each measure across the same four cutoffs; changing eligible populations also changes the interpretation of top-k overlap.

|   threshold |   eligible_topics |   spearman |   top_k_overlap |
|------------:|------------------:|-----------:|----------------:|
|          50 |            95.000 |      0.761 |           0.350 |
|         100 |            95.000 |      0.761 |           0.350 |
|         200 |            93.250 |      0.766 |           0.350 |

All **100,000** metadata records were processed; **0** were rejected, and **0** duplicate work IDs were removed. **13,213** records lack a DOI and **5** lack a title. Missing DOIs/titles are flagged rather than causing otherwise valid works to disappear. Population author/institution totals remain unavailable; known entity counts from the bounded corpus are exposed separately.

## Limits and conclusions

This is a retrospective study under a current frozen taxonomy, not a reconstruction of historical OpenAlex snapshots. Present-day classifications, indexing coverage, corrections, publication types, current retraction restrictions, and source publication dates affect interpretation. Backdated records may appear in today's historical years. The bounded metadata corpus and its observed citation edges are incomplete and must not be interpreted as the full citation graph.

The system separates overall field expansion from topic share, exposes mathematical redundancy between growth indicators, and provides a reproducible comparison against subsequent publication attention. Neither a high score nor favorable correlation demonstrates future scientific importance. Negative or unstable results remain valid findings.

## Provenance

- Dataset: `synevir-release-20261209`.
- Analytical fingerprint: `7ed8a95337e3dd3b8c80bf548ce3fd710d6f789a24a8dd0b6a51e5b8a144b194`.
- Scoring version: `relative-growth-v2`.
- Code fingerprint at analysis: `1e3bbc87a5faebd16776cb387187c666866f59a1b48cf03bf68da8fe67c90206`.
- Validation: all required checks passed before publication.
- Source: [OpenAlex](https://openalex.org/), CC0; [topic definitions](https://help.openalex.org/data/topics/), [work attributes](https://help.openalex.org/data/works/attributes/).
- Runtime/architecture and extraction limitations are documented in this repository. Source data remains in the shared Databricks workspace.
