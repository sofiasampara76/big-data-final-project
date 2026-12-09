# Scoring and graph evaluation protocol

Frozen for the review fixes on 2026-12-09, before any new ingestion or measured report regeneration.
Scoring version: `relative-growth-v2`. Evaluation version: `retrospective-v2`.

## Rankings

- Relative growth is the primary ranking; ties use ascending topic ID.
- Absolute growth remains available for interpretation. The shared field adjustment preserves its ordering.
- `composite` retains the legacy mean of growth, relative-growth and acceleration percentiles. It effectively
  weights the growth ordering twice and is labeled legacy in the explorer.
- `composite_candidate` is the predefined exploratory mean of relative-growth and acceleration percentiles.
  It is not promoted based on favorable observed performance. Both components can still be correlated.
- Percentiles use eligible topics only. Eligibility and all features use publication years through the cutoff.
- Existing releases remain immutable. A new run records the scoring and evaluation versions in its manifest.

## Retrospective comparisons

The primary outcome horizon remains two years, with cutoffs 2020–2023, recent-volume thresholds 50/100/200,
and top k = 10. Outcomes compare pooled publication share in the next h years with the last h observed years,
with one publication added to each topic total. Features retain the existing three-year windows.

Horizon sensitivity uses h = 1, 2 and 3 on the same feasible configured cutoffs: 2020–2022 for the current panel.
The `evaluation_set` column separates `primary` from `horizon_sensitivity`; summaries must not pool the sets
or different horizons. The main narrative always uses the primary comparison.

Report per-cutoff Spearman correlation and top-k overlap. The latest cutoff is a retrospective diagnostic;
all inspected periods remain retrospective, with overlapping outcomes. The deprecated compatibility column
`holdout` is false for newly computed results. `latest_cutoff` identifies the last cutoff in each comparison.

For random top-k selection, the overlap count follows Hypergeometric(N, k, k). Store its exact central 95%
reference range divided by k alongside the expected overlap k/N. This range describes uniform random
selection; it is not a confidence interval for a method or a test of independent historical experiments.

Absolute future log growth and future log-share growth differ by a common field adjustment, so these
rank-based metrics give the same ordering for the two targets. Their levels and signs retain different meanings.

## Topic networks

- Historical links are cumulative through the cutoff. Citation endpoints must both have been published by
  that cutoff. References dated earlier than their cited work's publication year are excluded before aggregation.
- Community stability uses 20 whole-work half samples, seed 0. Retention is determined by the parity of the
  final SHA-256 byte of `seed:sample_id:work_id`, identically in pandas and native Spark expressions.
  All co-assignment pairs from a work move together. A citation survives only when both works survive.
- A sample with no edges is still a sample and contributes singleton communities. If work-level samples
  were not computed, stability is unavailable; aggregated edges do not substitute for works.
- Comparisons by thirds use quantile boundaries without splitting ties. A cutoff unable to form three
  nonempty groups for both the network metric and growth is omitted from both sides and disclosed.
- Missing or degenerate partial correlations are unavailable, not evidence of no association.
- Narrative thresholds are descriptive wording conventions, not significance or equivalence tests.

## Scope of this repair PR

Acceleration formulas/display and historical-classification reconstruction are unchanged; their limitations
can be mentioned in the presentation. Local-mode hardening remains out of scope. EDA and release-readiness
changes are included in the same PR. Fresh ingestion, publication, app deployment and report regeneration
completed for `synevir-release-20261209`; see [cloud evidence](cloud_run.md). The protocol above was fixed
before this release's measurements and was not selected using its outcomes.
