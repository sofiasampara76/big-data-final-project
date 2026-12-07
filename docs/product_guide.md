# Product guide

## Open the explorer

Open [Research Landscape Explorer](https://research-landscape-synevir-7474643786169745.aws.databricksapps.com) with an account that has access to the team's app. On first use, review Databricks' authorization page. A workspace administrator manages teammate access. Users do not enter an OpenAlex API key in the product.

For release `synevir-integration-20261208`, the header shows **101 topics**, **1,991,379 publications represented**, **2015–2025**, and **100,000 metadata records**. The sidebar identifies the dataset and source completion time. **Refresh published dataset** loads a newly published release. A stopped SQL warehouse may take time to start.

All trends use the complete annual panel. Publication examples use the separate bounded metadata corpus. Its capped annual totals do not estimate publication volume. An explicit synthetic local preview displays a warning and must not be presented as OpenAlex findings.

## Topic explorer

Choose up to five topics, adjust the publication-year range, and switch **Measure** between **Publication count** and **Share of selected field**. A topic's count can rise while its share falls as the surrounding field expands.

Expand a topic to read its description, visit OpenAlex, and inspect up to 25 publication examples. These examples are neither a complete bibliography nor representative. Some topics have few metadata examples despite large population counts. **Download displayed annual data** exports the filtered comparison, including population denominators, as CSV.

## Indicator comparison

Select a **Cutoff year** and **Ranking indicator**. The chart shows the top 15 eligible topics. Early cutoffs can have no eligible topics: the method requires six observed publication years and at least 100 publications in the recent three-year window.

**Explain a topic** shows its composite and component percentile contributions. Percentiles express position among eligible topics at the cutoff; scores are not probabilities. The ranking-agreement expander displays indicator correlations. Growth and relative growth have identical orderings here because subtracting one common field-growth constant cannot change topic order. Their agreement is not independent evidence.

The **All topics, including eligibility explanations** expander includes unranked topics and their reasons. **Download cutoff indicators** exports the full cutoff table, including topics outside the chart's first 15.

## Evaluation and methodology

Choose minimum recent count 50, 100, or 200 and either **Spearman correlation** or **Top-ten overlap**. Each point is a historical cutoff. Features use years through the cutoff; outcomes compare pooled publication share in the following two years with the final two observed years. Volume and growth alone provide baselines.

Spearman correlation describes agreement across the eligible ranking. Top-ten overlap measures agreement among the highest-growth topics; fewer than ten eligible topics reduces the available k. A favorable overall correlation can coexist with poor top-ten agreement. Overlapping outcome windows are not independent experiments.

Read definitions and limitations beneath the table. Quality/provenance reports validation checks, missing-data statistics, reconciliation notes, and the fingerprint. **Download provenance manifest** exports these details as JSON. [The analysis report](analysis_report.md) contains measured findings and figures.

## Demonstration and troubleshooting

A short demo verifies the dataset header, compares topics in count/share views, opens publication examples, changes ranking cutoffs, explains the composite, compares evaluation measures, and downloads provenance. [Presentation notes](presentation_notes.md) give a timed outline.

If the app is waiting for a dataset or warehouse, allow the warehouse to start and refresh. An operator should inspect app logs, the warehouse resource, and service-principal table permissions. This state never displays replacement data. A new release appears only after successful validation/publication; failed runs leave the current release available. Follow [README deployment commands](../README.md).

For a temporary connection failure, use the committed [analysis report](analysis_report.md), figures, and [successful run](cloud_run.md) as evidence. Synthetic preview is useful for development, but is not a backup of the findings. Optional network visualization and a classification model are not implemented in this release.
