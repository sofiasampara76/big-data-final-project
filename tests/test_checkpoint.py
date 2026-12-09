import copy
import json
from pathlib import Path

import pyarrow.parquet as pq
import pytest
import yaml

from src.ingestion import ingest


@pytest.fixture
def setup(tmp_path, monkeypatch):
    root = Path(__file__).parents[1]
    settings = copy.deepcopy(yaml.safe_load((root / "config/config.yaml").read_text()))
    settings["project"].update(year_start=2015, year_end=2015)
    (tmp_path / "docs").mkdir()
    monkeypatch.setattr(ingest, "ROOT", tmp_path)
    monkeypatch.setattr(ingest.time, "sleep", lambda _: None)
    return settings


def page(session, params, *args):
    assert "api_key" not in params
    assert session.headers["Authorization"] == "Bearer test-key"
    values = [1] if params["cursor"] == "*" else [2, 3]
    return {"meta": {"count": 3, "next_cursor": "next" if values == [1] else None},
            "results": [{"id": f"https://openalex.org/W{x}", "publication_year": 2015} for x in values]}


def collected(run):
    ids = []
    for path in run.raw_dir.glob("works_*.parquet"):
        ids.extend(pq.read_table(path, columns=["work_id"]).column("work_id").to_pylist())
    return ids


def test_interruption_before_flush_replays_uncommitted_page(setup, monkeypatch):
    def interrupted(session, params, *args):
        if params["cursor"] != "*":
            raise RuntimeError("simulated crash")
        return page(session, params, *args)

    monkeypatch.setattr(ingest, "get_json", interrupted)
    run = ingest.IngestionRun(setup, "review@example.org", "test-key", 3, 1000, True)
    with pytest.raises(RuntimeError, match="simulated"):
        run.run()
    assert json.loads(run.checkpoint_path.read_text())["total_records"] == 0
    monkeypatch.setattr(ingest, "get_json", page)
    result = run.run()
    assert result["total_records"] == 3
    assert sorted(collected(run)) == ["W1", "W2", "W3"]


def test_crash_between_batch_write_and_checkpoint_recovers_without_overwrite(setup, monkeypatch):
    monkeypatch.setattr(ingest, "get_json", page)
    run = ingest.IngestionRun(setup, "review@example.org", "test-key", 3, 1, True)
    original = run.save_checkpoint

    def fail_after_write(checkpoint):
        if checkpoint["batch_number"] > 0:
            raise RuntimeError("crash after durable batch")
        original(checkpoint)

    monkeypatch.setattr(run, "save_checkpoint", fail_after_write)
    with pytest.raises(RuntimeError, match="durable"):
        run.run()
    assert collected(run) == ["W1"]
    restarted = ingest.IngestionRun(setup, "review@example.org", "test-key", 3, 1, True)
    result = restarted.run()
    assert result["total_records"] == 3
    assert sorted(collected(restarted)) == ["W1", "W2", "W3"]


def test_changed_scope_cannot_reuse_checkpoint(setup, monkeypatch):
    monkeypatch.setattr(ingest, "get_json", page)
    run = ingest.IngestionRun(setup, "review@example.org", "test-key", 3, 1000, True)
    run.run()
    changed = copy.deepcopy(setup)
    changed["project"]["exclude_retracted"] = False
    with pytest.raises(ValueError, match="different"):
        ingest.IngestionRun(changed, "review@example.org", "test-key", 3, 1000, True).run()


def test_no_resume_does_not_clobber_existing_extract(setup, monkeypatch):
    monkeypatch.setattr(ingest, "get_json", page)
    ingest.IngestionRun(setup, "review@example.org", "test-key", 3, 1000, True).run()
    with pytest.raises(ValueError, match="empty raw directory"):
        ingest.IngestionRun(setup, "review@example.org", "test-key", 3, 1000, False).run()
