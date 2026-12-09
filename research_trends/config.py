from __future__ import annotations

import hashlib
import json
import re
from dataclasses import asdict, dataclass, fields
from pathlib import Path

import yaml

TABLE_PREFIX = "research_trends_"
VOLUME_NAME = "research_trends_raw"
GRAPH_TABLES = ("gold_topic_pairs", "gold_network_nodes", "gold_network_evaluation", "gold_network_history")


@dataclass(frozen=True)
class ProjectConfig:
    start_year: int = 2015
    end_year: int = 2025
    subfields: tuple[str, ...] = ("1702", "1707")
    case_topics: tuple[str, ...] = (
        "T10028", "T10181", "T10215", "T10462", "T10775", "T11689", "T12026", "T11273"
    )
    work_types: tuple[str, ...] = ("article", "review", "preprint", "conference-paper")
    exclude_retracted: bool = True
    window: int = 3
    min_recent_count: int = 100
    sensitivity_thresholds: tuple[int, ...] = (50, 100, 200)
    evaluation_cutoffs: tuple[int, ...] = (2020, 2021, 2022, 2023)
    outcome_horizon: int = 2
    top_k: int = 10
    requests_per_second: float = 3.0
    request_budget_usd: float = 0.50
    batch_pages: int = 10
    collection_mode: str = "complete_cases"
    collection_limit: int = 100000
    metadata_selection: str = "publication_date"
    sampling_seed: int = 42

    def __post_init__(self):
        if not 1900 <= self.start_year <= self.end_year <= 2100:
            raise ValueError("Invalid publication year range")
        if self.window < 2 or self.outcome_horizon < 1 or self.top_k < 1:
            raise ValueError("Window, outcome horizon, and top_k must be positive (window >= 2)")
        if self.min_recent_count < 1 or any(x < 1 for x in self.sensitivity_thresholds):
            raise ValueError("Volume thresholds must be positive")
        if not self.case_topics or any(not re.fullmatch(r"T\d+", t) for t in self.case_topics):
            raise ValueError("case_topics must contain canonical OpenAlex topic IDs")
        if not self.subfields or any(not re.fullmatch(r"\d+", s) for s in self.subfields):
            raise ValueError("subfields must contain numeric IDs")
        if len(set(self.case_topics)) != len(self.case_topics):
            raise ValueError("Duplicate case topic IDs")
        if not self.work_types or any(not re.fullmatch(r"[a-z-]+", t) for t in self.work_types):
            raise ValueError("Invalid work type")
        if not 0 < self.requests_per_second <= 10 or not 0 < self.request_budget_usd <= 1:
            raise ValueError("Use 0 < request rate <= 10 and 0 < free-tier budget <= 1")
        if not 1 <= self.batch_pages <= 100:
            raise ValueError("batch_pages must be between 1 and 100")
        if self.collection_mode not in {"bounded", "complete_cases"}:
            raise ValueError("collection_mode must be bounded or complete_cases")
        if self.collection_limit < len(self.years):
            raise ValueError("collection_limit must allow at least one work per year")
        if self.metadata_selection not in {"publication_date", "random"}:
            raise ValueError("metadata_selection must be publication_date or random")
        if not isinstance(self.sampling_seed, int) or not 0 <= self.sampling_seed < 2 ** 31:
            raise ValueError("sampling_seed must be a nonnegative 32-bit integer")
        if self.metadata_selection == "random" and -(-self.collection_limit // len(self.years)) > 10000:
            raise ValueError("Random metadata selection supports at most 10000 works per year")
        for cutoff in self.evaluation_cutoffs:
            if cutoff - 2 * self.window + 1 < self.start_year or cutoff + self.outcome_horizon > self.end_year:
                raise ValueError(f"Cutoff {cutoff} has insufficient history or outcome data")

    @classmethod
    def load(cls, path: str | Path) -> ProjectConfig:
        data = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
        if "project" in data:
            project, api, thresholds = data["project"], data["openalex"], data["thresholds"]
            data = {
                "start_year": project["year_start"], "end_year": project["year_end"],
                "subfields": [str(s).lstrip("S") for s in project["subfield_ids"]],
                "case_topics": project.get("case_topic_ids", cls().case_topics),
                "work_types": project.get("work_types", cls().work_types),
                "exclude_retracted": project.get("exclude_retracted", True),
                "window": thresholds.get("history_window_years", 3),
                "min_recent_count": thresholds.get("min_recent_works", 100),
                "sensitivity_thresholds": thresholds.get("sensitivity_thresholds", [50, 100, 200]),
                "evaluation_cutoffs": thresholds.get("evaluation_cutoffs", [2020, 2021, 2022, 2023]),
                "outcome_horizon": thresholds.get("backtest_horizon_years", 2),
                "top_k": thresholds.get("top_k", 10),
                "requests_per_second": api.get("requests_per_second", 3),
                "request_budget_usd": api.get("request_budget_usd", .50),
                "batch_pages": api.get("batch_pages", 10),
                "collection_mode": api.get("collection_mode", "bounded"),
                "collection_limit": api.get("collection_limit", 100000),
                "metadata_selection": api.get("metadata_selection", "publication_date"),
                "sampling_seed": api.get("sampling_seed", 42),
            }
        unknown = set(data) - {f.name for f in fields(cls)}
        if unknown:
            raise ValueError(f"Unknown configuration keys: {sorted(unknown)}")
        for key in ("subfields", "case_topics", "work_types", "sensitivity_thresholds", "evaluation_cutoffs"):
            if key in data:
                data[key] = tuple(data[key])
        return cls(**data)

    @property
    def fingerprint(self) -> str:
        return hashlib.sha256(json.dumps(asdict(self), sort_keys=True).encode()).hexdigest()[:16]

    @property
    def years(self) -> range:
        return range(self.start_year, self.end_year + 1)

    def work_filter(self, year: int | None = None, *, case: bool = False, subfield: str | None = None) -> str:
        parts = [f"publication_year:{year if year is not None else f'{self.start_year}-{self.end_year}'}",
                 f"type:{'|'.join(self.work_types)}"]
        if self.exclude_retracted:
            parts.append("is_retracted:false")
        if case:
            parts.append(f"primary_topic.id:{'|'.join(self.case_topics)}")
        if subfield:
            parts.append(f"primary_topic.subfield.id:{subfield}")
        return ",".join(parts)


def identifier(value: str) -> str:
    """Quote a configuration identifier, never an arbitrary SQL expression."""
    if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", value):
        raise ValueError(f"Invalid SQL identifier: {value!r}")
    return f"`{value}`"


def dataset_id(value: str) -> str:
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,95}", value):
        raise ValueError("Dataset ID must contain only letters, digits, underscores, or hyphens")
    return value
