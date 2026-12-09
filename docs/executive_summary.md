# Scientific Research Landscape Explorer — executive summary

The project examines publication attention across Artificial Intelligence and Computer Vision, 2015–2025.
Release `synevir-release-20261209` contains a complete panel of **101 topics**, **1,111 topic-year observations**,
and **1,994,697 qualifying publications**, plus **100,000 retained metadata records.
Metadata was selected randomly within each year using seed 42 under annual quotas. Population trends use the independent aggregate panel.

Relative growth is the primary topic ranking. Absolute and relative growth have identical ordering under the shared
field denominator; the original composite duplicates that ordering and is retained as a legacy comparison. A predefined
50/50 relative-growth–acceleration score is exploratory. Scores describe attention, not scientific importance.

For historical cutoffs 2020–2023 at the 100-publication threshold, the mean Spearman association with subsequent two-year
share growth was **0.788** for relative growth, **0.413** for publication volume, and **0.582** for the
exploratory candidate. Per-cutoff results and top-ten overlap are reported separately: overall ordering and identification
of extreme winners are distinct tasks. Horizons 1/2/3 are compared on common cutoffs without selecting a favorable horizon.

The metadata corpus supplies co-assignment and partial citation networks, consensus Louvain communities, participation,
betweenness, and historical associations after accounting for growth. Communities and stability are recomputed from this
release. Whole-work resampling, citation
chronology checks, tie-preserving comparisons, and explicit unavailable estimates support interpretation.

The explorer provides five views: findings, topic comparisons, indicators, networks, and methodology. Databricks retains
raw inputs and versioned Delta tables; the app verifies published table contracts and uses one dataset ID across views.
The repository contains code, tests, configuration and generated documentation. Source coverage, annual stratification,
incomplete citations and overlapping retrospective outcomes limit generalization. See [the analysis report](analysis_report.md)
and [cloud-run evidence](cloud_run.md) for measurements, validation, and provenance.
