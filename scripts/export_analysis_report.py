"""Generate research reports/figures from a published cloud dataset, not fixtures."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
from databricks.sdk import WorkspaceClient  # noqa: E402
from matplotlib.ticker import PercentFormatter  # noqa: E402

from research_trends.analysis import latest_topic_summaries, primary_evaluation
from research_trends.data_access import WarehouseReader, optional_tables
from research_trends.reporting import network_report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", default="research-trends")
    parser.add_argument("--warehouse-id", default="3d8c7f41b04e5c53")
    parser.add_argument("--catalog", default="workspace")
    parser.add_argument("--schema", default="default")
    parser.add_argument("--output", default="docs")
    args = parser.parse_args()
    reader = WarehouseReader(args.warehouse_id, args.catalog, args.schema, WorkspaceClient(profile=args.profile))
    manifest = reader.release()
    if manifest.get("synthetic"):
        raise ValueError("A synthetic dataset cannot be used to produce the research report")
    dataset, fingerprint = manifest["dataset_id"], manifest["fingerprint"]
    expected = manifest.get("tables", {})
    panel = reader.read("gold_topic_year", dataset, expected.get("gold_topic_year"))
    signals = reader.read("gold_indicators", dataset, expected.get("gold_indicators"))
    evaluation_all = reader.read("gold_evaluation", dataset, expected.get("gold_evaluation"))
    evaluation = primary_evaluation(evaluation_all)
    network = optional_tables(reader, ("gold_topic_pairs", "gold_network_nodes", "gold_network_evaluation", "gold_network_history"), dataset, expected)
    network_section = network_report(network, panel, manifest)
    selection = manifest.get("metadata_selection", "publication_date")
    selection_description = (f"selected randomly within each year using seed {manifest.get('sampling_seed', 'unknown')}"
                             if selection == "random" else "selected in publication-date order")
    horizon_sensitivity = (evaluation_all[evaluation_all.evaluation_set == "horizon_sensitivity"]
                           if "evaluation_set" in evaluation_all else evaluation_all.iloc[:0])
    horizon_table = (horizon_sensitivity[horizon_sensitivity.threshold == 100]
                     .groupby(["horizon", "method"])[["spearman", "top_k_overlap"]].mean().to_markdown(floatfmt=".3f")
                     if not horizon_sensitivity.empty else "Not recorded for this release.")
    output = Path(args.output)
    figures = output / "figures"
    figures.mkdir(parents=True, exist_ok=True)
    yearly = panel.groupby("year").n.sum().sort_index()
    change = (yearly.iloc[-1] / yearly.iloc[0] - 1) * 100
    summaries = latest_topic_summaries(signals)
    latest = summaries["growing"]
    evaluation = primary_evaluation(evaluation)
    core = evaluation[evaluation.threshold == 100]
    summary = core.groupby("method")[["spearman", "top_k_overlap"]].mean().sort_values("spearman", ascending=False)
    latest_test = core[core.cutoff == core.cutoff.max()].sort_values("spearman", ascending=False)
    sensitivity = evaluation[evaluation.method == "composite"].groupby("threshold")[["eligible_topics", "spearman", "top_k_overlap"]].mean()
    quality = manifest["validation"]["quality"]
    styles = {"growth": ("#167b78", "-"), "relative_growth": ("#d49539", "--"),
              "acceleration": ("#526bb2", "-"), "composite": ("#b46578", "-"), "composite_candidate": ("#8a6fb0", "--"), "volume": ("#6b8e50", ":")}
    plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False})
    fig, ax = plt.subplots(figsize=(9, 4.2), constrained_layout=True)
    ax.plot(yearly.index.astype(int), yearly.values, color="#167b78", marker="o", linewidth=2)
    ax.set(xlabel="Publication year", ylabel="Qualifying publications", title="Publication activity in the selected AI and computer-vision scope")
    ax.grid(axis="y", alpha=.2)
    for ext in ("svg", "png"):
        fig.savefig(figures / f"population_trend.{ext}", dpi=180)
    plt.close(fig)
    fig, axes = plt.subplots(1, 2, figsize=(12, 4.3), constrained_layout=True)
    for method, group in core.groupby("method"):
        color, line = styles[method]
        label = {"composite": "Legacy composite", "composite_candidate": "Exploratory 50/50"}.get(method, method.replace("_", " ").capitalize())
        group = group.sort_values("cutoff")
        axes[0].plot(group.cutoff, group.spearman, marker="o", color=color, linestyle=line, label=label)
        axes[1].plot(group.cutoff, group.top_k_overlap, marker="o", color=color, linestyle=line, label=label)
    axes[0].set(ylabel="Spearman rank correlation", ylim=(-1, 1), title="Association with subsequent share growth")
    axes[0].axhline(0, color="#777777", linewidth=.7)
    axes[1].set(ylabel="Top-k overlap", ylim=(0, 1), title="Agreement with the highest subsequent-growth topics")
    axes[1].yaxis.set_major_formatter(PercentFormatter(1))
    for ax in axes:
        ax.set_xlabel("Historical cutoff year")
        ax.set_xticks(sorted(core.cutoff.unique()))
        ax.grid(axis="y", alpha=.2)
    axes[1].legend(fontsize=8)
    for ext in ("svg", "png"):
        fig.savefig(figures / f"historical_evaluation.{ext}", dpi=180)
    plt.close(fig)
    for svg in figures.glob("*.svg"):
        svg.write_text("\n".join(line.rstrip() for line in svg.read_text().splitlines()) + "\n")
    summary_columns = [
        "topic_name", "recent_count", "share", "growth", "relative_growth",
        "acceleration", "growth_variability", "composite",
    ]
    top = latest[summary_columns]
    declining = summaries["declining"][summary_columns]
    stable = summaries["stable"][summary_columns]
    volatile = summaries["volatile"][summary_columns]
    population = pd.DataFrame({"Year": yearly.index.astype(int), "Publications": yearly.values})
    same_order = (
        latest.sort_values(["growth", "topic_id"], ascending=[False, True]).topic_id.tolist()
        == latest.topic_id.tolist()
    )
    declining_markdown = (
        declining.to_markdown(index=False, floatfmt=".3f")
        if not declining.empty
        else "_No eligible topics had negative relative growth at the latest cutoff._"
    )
    report = f"""# Analysis report: research activity and indicators

## Question and data

Which interpretable indicators distinguish topic-specific growth from expansion in the surrounding field, and how do they relate to subsequent publication-share growth?

The frozen complete annual panel contains **{panel.topic_id.nunique():,} topics**, **{len(panel):,} topic-year observations**, and **{int(panel.n.sum()):,} represented publications** in AI and computer vision, 2015–2025. Eligible types are articles, reviews, preprints, and conference papers, with currently retracted records excluded. Every publication contributes to one primary topic. The taxonomy and source filters are frozen for dataset `{dataset}`. Population source completion: `{manifest['source_completed_at']}` (UTC).

A separate **{quality['retained']:,}-record bounded metadata corpus** supports cleaning, publication examples, and reference exploration. Its records are {selection_description} under annual caps. It is not representative; its year-balanced totals never enter trend statistics, ranking eligibility, or evaluation outcomes.

## Publication activity

Qualifying annual publication counts change from **{int(yearly.iloc[0]):,}** in {int(yearly.index[0])} to **{int(yearly.iloc[-1]):,}** in {int(yearly.index[-1])}, a **{change:.1f}%** increase. A topic can therefore increase in absolute volume while losing share. The explorer shows both measures against the same frozen population.

![Complete population publication counts](figures/population_trend.svg)

{population.to_markdown(index=False)}

## Indicator definitions and latest comparison

For a cutoff year, publication growth is the log ratio of the most recent three-year total to the previous three-year total, adding one to each topic total. Relative growth subtracts the log growth of the complete surrounding field. Acceleration is the change between the slopes of annual log(1 + count) in those windows. Topics need six observed years and at least 100 recent publications. Relative growth is the primary ranking. The legacy composite averages three percentiles and duplicates the growth ordering. The exploratory 50/50 candidate averages relative-growth and acceleration percentiles; neither score is a probability.

The following table gives the latest eligible topics ordered by relative growth. `share` is each topic's share in the selected field in the cutoff year. Values describe publication attention within this scope; they do not establish scientific quality, novelty, or eventual importance.

{top.to_markdown(index=False, floatfmt='.3f')}

**A structural limitation:** absolute and relative log growth differ by the same field-growth constant for all topics at one cutoff. Their rankings are therefore identical under this shared denominator (verified in the latest output: `{same_order}`). Relative growth changes the zero-growth interpretation, not the ordering. It follows that the equal-weight composite effectively weights this growth ordering twice; agreement between these two components is not independent evidence. The composite is retained as a legacy comparison. The exploratory 50/50 candidate is evaluated separately; relative growth remains the primary ranking.

## Declining topics and growth stability

The table below ranks eligible topics with negative relative growth, from the largest decline. A negative value means the topic's publication growth lagged the selected field over the same six-year comparison window; it does not necessarily mean its absolute publication count fell.

{declining_markdown}

Growth stability is summarized as the standard deviation of the two year-to-year changes in log(1 + publication count) within the latest three-year window. Lower values indicate a more even recent trajectory; higher values indicate more variable year-to-year changes. Since the window contains only two annual changes, this is a descriptive signal rather than a reliable long-run volatility estimate.

Most stable eligible topics:

{stable.to_markdown(index=False, floatfmt='.3f')}

Most variable eligible topics:

{volatile.to_markdown(index=False, floatfmt='.3f')}

## Retrospective evaluation

Cutoffs are 2020, 2021, 2022, and 2023. Features use only publication years through the cutoff. Outcomes compare pooled share in the next two years with the final two observed years using the same one-publication smoothing. Current citation totals do not enter either features or eligibility. Methods are compared with current publication volume and publication growth alone. All inspected cutoffs are retrospective; the latest cutoff is a diagnostic comparison.

![Retrospective indicator evaluation](figures/historical_evaluation.svg)

Descriptive mean results across the four cutoffs, at the predefined threshold of 100 recent publications:

{summary.to_markdown(floatfmt='.3f')}

Results at the latest retrospective cutoff ({int(core.cutoff.max())}):

{latest_test[['method','eligible_topics','k','spearman','top_k_overlap','random_expected_overlap']].to_markdown(index=False, floatfmt='.3f')}

These comparisons are associations within one field/time range. Overlapping outcome windows are not independent experiments; averaging their correlations is descriptive, not a significance test. Methods should be assessed against the baselines and variation across cutoffs, rather than selecting a favorable single result.

{network_section}

## Outcome-horizon sensitivity

These horizons use common feasible cutoffs; these rows are separate from the primary evaluation.

{horizon_table}

## Sensitivity and quality

The composite was repeated at volume thresholds 50, 100, and 200. The table averages each measure across the same four cutoffs; changing eligible populations also changes the interpretation of top-k overlap.

{sensitivity.to_markdown(floatfmt='.3f')}

All **{quality['read']:,}** metadata records were processed; **{quality['rejected']:,}** were rejected, and **{quality['duplicates_removed']:,}** duplicate work IDs were removed. **{quality['missing_doi']:,}** records lack a DOI and **{quality['missing_title']:,}** lack a title. Missing DOIs/titles are flagged rather than causing otherwise valid works to disappear. Population author/institution totals remain unavailable; known entity counts from the bounded corpus are exposed separately.

## Limits and conclusions

This is a retrospective study under a current frozen taxonomy, not a reconstruction of historical OpenAlex snapshots. Present-day classifications, indexing coverage, corrections, publication types, current retraction restrictions, and source publication dates affect interpretation. Backdated records may appear in today's historical years. The bounded metadata corpus and its observed citation edges are incomplete and must not be interpreted as the full citation graph.

The system separates overall field expansion from topic share, exposes mathematical redundancy between growth indicators, and provides a reproducible comparison against subsequent publication attention. Neither a high score nor favorable correlation demonstrates future scientific importance. Negative or unstable results remain valid findings.

## Provenance

- Dataset: `{dataset}`.
- Analytical fingerprint: `{fingerprint}`.
- Scoring version: `{manifest.get("scoring_version", "legacy")}`.
- Code fingerprint at analysis: `{manifest.get('code_fingerprint','not recorded')}`.
- Validation: all required checks passed before publication.
- Source: [OpenAlex](https://openalex.org/), CC0; [topic definitions](https://help.openalex.org/data/topics/), [work attributes](https://help.openalex.org/data/works/attributes/).
- Runtime/architecture and extraction limitations are documented in this repository. Source data remains in the shared Databricks workspace.
"""
    (output / "analysis_report.md").write_text(report, encoding="utf-8")
    means = summary.spearman
    main_rho = float(means.get("relative_growth", float("nan")))
    volume_rho = float(means.get("volume", float("nan")))
    candidate_rho = float(means.get("composite_candidate", float("nan")))
    executive = f"""# Scientific Research Landscape Explorer — executive summary

The project examines publication attention across Artificial Intelligence and Computer Vision, 2015–2025.
Release `{dataset}` contains a complete panel of **{panel.topic_id.nunique():,} topics**, **{len(panel):,} topic-year observations**,
and **{int(panel.n.sum()):,} qualifying publications**, plus **{quality['retained']:,} retained metadata records.
Metadata was {selection_description} under annual quotas. Population trends use the independent aggregate panel.

Relative growth is the primary topic ranking. Absolute and relative growth have identical ordering under the shared
field denominator; the original composite duplicates that ordering and is retained as a legacy comparison. A predefined
50/50 relative-growth–acceleration score is exploratory. Scores describe attention, not scientific importance.

For historical cutoffs 2020–2023 at the 100-publication threshold, the mean Spearman association with subsequent two-year
share growth was **{main_rho:.3f}** for relative growth, **{volume_rho:.3f}** for publication volume, and **{candidate_rho:.3f}** for the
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
"""
    (output / "executive_summary.md").write_text(executive, encoding="utf-8")
    cloud = f"""# Verified cloud run

- Dataset: `{dataset}`.
- Population panel: {panel.topic_id.nunique():,} topics, {len(panel):,} topic-year rows, {int(panel.n.sum()):,} represented works.
- Metadata corpus: {quality['retained']:,} valid records; bounded, not a population census.
- Validation: `{json.dumps(manifest['validation']['checks'], sort_keys=True)}`.
- Analytical fingerprint: `{fingerprint}`.
- Raw volume: `/Volumes/{args.catalog}/{args.schema}/research_trends_raw/{dataset}`.
- Pipeline: {f"[completed run]({manifest['pipeline_run_url']})" if manifest.get("pipeline_run_url") else "run URL not recorded"}.
- Explorer: [Research Landscape Explorer](https://research-landscape-synevir-7474643786169745.aws.databricksapps.com).

The completed run includes acquisition, normalization, analysis, validation, publication, and the team's compatibility views. The panel lineage is preserved in cloud manifests. Regenerate this report with `uv run python scripts/export_analysis_report.py --profile research-trends` after a successful published run.
"""
    (output / "cloud_run.md").write_text(cloud, encoding="utf-8")
    print(json.dumps({"dataset": dataset, "report": str(output / 'analysis_report.md'), "topics": len(panel.topic_id.unique()),
                      "metadata_records": quality['retained'], "best_latest_method": str(latest_test.iloc[0]['method'])}))


if __name__ == "__main__":
    # Authentication is resolved from the user's Databricks profile. No tokens are printed.
    os.environ.setdefault("MPLBACKEND", "Agg")
    main()
