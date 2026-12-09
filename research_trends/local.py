"""Local real-data build: OpenAlex -> files on disk -> the same Gold frames the cloud pipeline writes.

This is a laptop-sized path for development and demos without Databricks access. It uses the
same panel acquisition, indicators, evaluation, and network code as the cloud pipeline. The
metadata corpus is a seeded random sample per publication year (OpenAlex ``sample``), not the
cloud corpus, so its network results can differ from a cloud release. No API key is needed:
aggregate counts and sample pages work within OpenAlex's shared free budget.
"""
from __future__ import annotations

import gzip
import json
from pathlib import Path

import pandas as pd

from research_trends.analysis import (
    EVALUATION_VERSION,
    SCORING_VERSION,
    all_indicators,
    analytic_fingerprint,
    evaluate,
    validate_panel,
)
from research_trends.config import ProjectConfig
from research_trends.network import network_outputs, pair_counts, sampled_pair_counts, works_from_records
from research_trends.openalex import OpenAlexClient, acquire_panel, utc_now
from research_trends.storage import FileStore

FRAMES = ("gold_topic_year", "gold_indicators", "gold_evaluation", "dim_topics", "gold_reconciliation",
          "gold_topic_pairs", "gold_network_nodes", "gold_network_evaluation", "gold_network_history",
          "works")
SELECT = "id,publication_year,publication_date,title,doi,type,primary_topic,topics,referenced_works"


def fetch_sample(client: OpenAlexClient, root: Path, config: ProjectConfig, per_year: int, seed: int) -> list[dict]:
    """Seeded random sample of qualifying works per year; each year is cached as one gzip file."""
    records = []
    for year in config.years:
        path = root / "works_sample" / f"year={year}_n={per_year}_seed={seed}.jsonl.gz"
        if not path.exists():
            year_records = []
            subfields = "|".join(config.subfields)
            for page in range(1, -(-per_year // 200) + 1):
                result = client.get("/works", {"filter": f"{config.work_filter(year)},primary_topic.subfield.id:{subfields}",
                                               "sample": per_year, "seed": seed, "per_page": 200, "page": page,
                                               "select": SELECT})
                year_records += result.get("results", [])
                if len(result.get("results", [])) < 200:
                    break
            path.parent.mkdir(parents=True, exist_ok=True)
            temporary = path.with_suffix(".tmp")
            with gzip.open(temporary, "wt", encoding="utf-8") as handle:
                handle.writelines(json.dumps(record) + "\n" for record in year_records)
            temporary.replace(path)
        with gzip.open(path, "rt", encoding="utf-8") as handle:
            records += [json.loads(line) for line in handle]
    return records


def build(root: str | Path, config: ProjectConfig, *, dataset: str = "local-openalex",
          per_year: int = 2000, seed: int = 42, api_key: str | None = None) -> dict:
    root = Path(root)
    client = OpenAlexClient(api_key, rate=config.requests_per_second, budget=config.request_budget_usd)
    try:
        panel_data = acquire_panel(client, FileStore(root), dataset, config)
        records = fetch_sample(client, root / dataset, config, per_year, seed)
    finally:
        client.close()
    panel = pd.DataFrame(panel_data["records"])
    validate_panel(panel, config)
    topics = pd.DataFrame([{"topic_id": t["id"].rsplit("/", 1)[-1], "topic_name": t["display_name"],
                            "description": t.get("description", ""), "subfield_name": t["subfield"]["display_name"],
                            "subfield_id": t["subfield"]["id"].rsplit("/", 1)[-1],
                            "is_case_study": t["id"].rsplit("/", 1)[-1] in config.case_topics}
                           for t in panel_data["topics"]])
    works, names = works_from_records(records)
    scope = set(panel.topic_id)
    works = works[works.topic_id.isin(scope) & works.year.between(config.start_year, config.end_year)].reset_index(drop=True)
    details = {r["id"].rsplit("/", 1)[-1]: r for r in records}
    works["title"] = works.work_id.map(lambda w: details[w].get("title"))
    works["doi"] = works.work_id.map(lambda w: details[w].get("doi"))
    frames = {"gold_topic_year": panel, "gold_indicators": all_indicators(panel, config),
              "gold_evaluation": evaluate(panel, config), "dim_topics": topics,
              "gold_reconciliation": pd.DataFrame(columns=["topic_id", "year", "n", "count", "difference"])}
    pairs = pair_counts(works)
    frames.update(network_outputs(pairs, names, panel, config, sampled_pairs=sampled_pair_counts(works)))
    fingerprint = analytic_fingerprint(frames)
    frames["works"] = works
    out = root / dataset / "gold"
    out.mkdir(parents=True, exist_ok=True)
    for name, frame in frames.items():
        frame.to_parquet(out / f"{name}.parquet", index=False)
    manifest = {"dataset_id": dataset, "fingerprint": fingerprint, "source_completed_at": panel_data["completed_at"],
                "scoring_version": SCORING_VERSION, "evaluation_version": EVALUATION_VERSION,
                "network_quality": {"future_citations_excluded": pairs.attrs["future_citations_excluded"]},
                "built_at": utc_now(), "panel_topics": int(panel.topic_id.nunique()), "panel_works": int(panel.n.sum()),
                "metadata_records": len(works), "collection_mode": "local_random_sample",
                "selection": f"OpenAlex random sample, {per_year} works per year, seed {seed}",
                "validation": {"passed": True, "checks": {"complete_panel": True, "unique_work_ids": works.work_id.is_unique},
                               "quality": {"retained": len(works), "missing_doi": int(works.doi.isna().sum()),
                                           "missing_title": int(works.title.isna().sum())}}}
    (root / dataset / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


class LocalReader:
    """Same interface as ``WarehouseReader`` for a locally built dataset directory."""

    def __init__(self, directory: str | Path):
        self.directory = Path(directory)
        if not (self.directory / "manifest.json").exists():
            raise LookupError(f"No local dataset at {self.directory}. Run: python -m scripts.build_local_dataset")

    def release(self) -> dict:
        return json.loads((self.directory / "manifest.json").read_text(encoding="utf-8"))

    def read(self, name: str, dataset: str) -> pd.DataFrame:
        if name not in FRAMES:
            raise ValueError("Table is outside the explorer's read contract")
        return pd.read_parquet(self.directory / "gold" / f"{name}.parquet")

    def examples(self, topic: str, dataset: str) -> pd.DataFrame:
        works = self.read("works", dataset)
        return (works[works.topic_id == topic].sort_values(["year", "work_id"], ascending=[False, True])
                [["work_id", "title", "year", "doi"]].head(25))
