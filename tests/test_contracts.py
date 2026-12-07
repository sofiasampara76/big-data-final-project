from dataclasses import asdict, replace
from pathlib import Path

import pytest

from research_trends.config import ProjectConfig
from research_trends.contracts import contract_views
from research_trends.openalex import IngestionError, reuse_panel
from research_trends.storage import FileStore, write_json


def test_canonical_team_config():
    config = ProjectConfig.load(Path(__file__).parents[1] / "config/config.yaml")
    assert config.subfields == ("1702", "1707")
    assert config.collection_mode == "bounded" and config.collection_limit == 100000
    assert config.outcome_horizon == 2 and config.top_k == 10


def test_scope_checked_panel_reuse(tmp_path):
    previous = ProjectConfig()
    current = replace(previous, collection_mode="bounded")
    store = FileStore(tmp_path)
    write_json(store, "source/config.json", {"fingerprint": previous.fingerprint, "config": asdict(previous)})
    snapshot = {"complete": True, "config_fingerprint": previous.fingerprint, "topics": [],
                "records": [{"topic_id": "T1", "year": 2015, "n": 123}], "completed_at": "2026-12-07"}
    write_json(store, "source/panel/complete.json", snapshot)
    reused = reuse_panel(store, "source", "target", current)
    assert reused["records"] == snapshot["records"]
    assert reused["reused_from_dataset"] == "source"
    with pytest.raises(IngestionError, match="exclude_retracted"):
        reuse_panel(store, "source", "different", replace(current, exclude_retracted=False))


def test_compatibility_views_separate_primary_counts_from_metadata():
    views = contract_views("`workspace`.`default`")
    assert set(views) == {"works", "work_topics", "citations", "topic_year", "topic_scores", "metadata_topic_year"}
    assert "gold_topic_year" in views["topic_year"]
    assert "'primary' AS counting_method" in views["topic_year"]
    assert "gold_metadata_topic_year" in views["metadata_topic_year"]
    assert "ROW_NUMBER" in views["topic_scores"] and "cutoff_year" in views["topic_scores"]
