"""Read-only checks of a published release; writes only a small verification summary."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from databricks.sdk import WorkspaceClient

from research_trends.analysis import primary_evaluation, validate_panel
from research_trends.config import TABLE_PREFIX, ProjectConfig, identifier
from research_trends.data_access import WarehouseReader


def verify(reader: WarehouseReader, manifest: dict) -> dict:
    dataset = manifest["dataset_id"]
    if not manifest.get("validation", {}).get("passed"):
        raise ValueError("Release validation did not pass")
    expected = manifest.get("tables", {})
    if not expected:
        raise ValueError("This release does not contain table integrity contracts")
    frames = {name: reader.read(name, dataset, info) for name, info in expected.items()}
    panel, topics, scores, evaluation = (frames[name] for name in
                                        ("gold_topic_year", "dim_topics", "gold_indicators", "gold_evaluation"))
    config = ProjectConfig(**manifest["config"])
    validate_panel(panel, config, set(topics.topic_id))
    if int(panel.n.sum()) != manifest["panel_works"]:
        raise ValueError("Population total disagrees with manifest")
    latest = scores[(scores.cutoff == scores.cutoff.max()) & scores.eligible]
    order = latest.sort_values(["relative_growth", "topic_id"], ascending=[False, True]).topic_id.tolist()
    if order != latest.sort_values("rank").topic_id.tolist():
        raise ValueError("Saved ranks do not follow the primary method")
    primary = primary_evaluation(evaluation)
    if set(primary.horizon) != {config.outcome_horizon} or primary.holdout.any():
        raise ValueError("Primary evaluation protocol does not match the release")
    nodes, pairs = frames["gold_network_nodes"], frames["gold_topic_pairs"]
    if len(nodes) != 2 * len(topics) or not nodes.stability_method.eq("work_resampling").all():
        raise ValueError("Network nodes/stability are incomplete")
    if (pairs.source == pairs.target).any():
        raise ValueError("Self-topic links entered the graph")
    silver = f"{reader.namespace}.{identifier(TABLE_PREFIX + 'silver_works')}"
    annual = reader.query(f"SELECT year, COUNT(*) AS records, MIN(publication_date) AS first_date, "
                          f"MAX(publication_date) AS last_date FROM {silver} WHERE dataset_id=:dataset_id GROUP BY year ORDER BY year",
                          {"dataset_id": dataset})
    if int(annual.records.sum()) != manifest["metadata_records"] or set(annual.year) != set(config.years):
        raise ValueError("Metadata counts/year coverage disagree with manifest")
    citations = reader.query(f"""WITH works AS (
        SELECT work_id, year, topic_id, referenced_works FROM {silver} WHERE dataset_id=:dataset_id
        ), refs AS (
        SELECT work_id, year, topic_id, EXPLODE(referenced_works) AS cited_id FROM works
        ) SELECT COUNT_IF(c.year <= r.year) AS valid_pairs,
                 COUNT_IF(c.year > r.year) AS future_pairs
          FROM refs r JOIN works c ON r.cited_id=c.work_id WHERE r.topic_id != c.topic_id""",
        {"dataset_id": dataset})
    valid, future = int(citations.valid_pairs.iloc[0]), int(citations.future_pairs.iloc[0])
    if valid != int(pairs[pairs.layer == "citation"].works.sum()):
        raise ValueError("Stored citation weights disagree with source works")
    if future != manifest["network_quality"]["future_citations_excluded"]:
        raise ValueError("Citation chronology exclusion count is inconsistent")
    return {"dataset_id": dataset, "fingerprint": manifest["fingerprint"], "tables_verified": len(frames),
            "panel_topics": len(topics), "panel_rows": len(panel), "population_works": int(panel.n.sum()),
            "metadata_records": int(annual.records.sum()), "eligible_latest_topics": len(latest),
            "network_pair_rows": len(pairs), "citation_links": valid, "future_citations_excluded": future,
            "linked_communities_by_layer": nodes[nodes.field_degree > 0].groupby("layer").community.nunique().to_dict(),
            "isolated_topics_by_layer": nodes[nodes.field_degree == 0].groupby("layer").size().to_dict(),
            "metadata_years": json.loads(annual.to_json(orient="records")),
            "pipeline_run_url": manifest.get("pipeline_run_url"), "passed": True}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", default="research-trends")
    parser.add_argument("--warehouse-id", default="3d8c7f41b04e5c53")
    parser.add_argument("--catalog", default="workspace")
    parser.add_argument("--schema", default="default")
    parser.add_argument("--dataset-id", required=True)
    parser.add_argument("--output")
    args = parser.parse_args()
    reader = WarehouseReader(args.warehouse_id, args.catalog, args.schema, WorkspaceClient(profile=args.profile))
    manifest = reader.release()
    if manifest["dataset_id"] != args.dataset_id:
        raise ValueError("The requested release is not the latest published dataset")
    summary = verify(reader, manifest)
    if args.output:
        Path(args.output).write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary))


if __name__ == "__main__":
    main()
