from dataclasses import replace

import numpy as np
import pandas as pd
import pytest

from research_trends.analysis import analytic_fingerprint, validate_panel
from research_trends.config import ProjectConfig
from research_trends.data_access import (
    MissingTableError,
    QueryError,
    WarehouseReader,
    optional_tables,
    validate_table,
)
from research_trends.openalex import IngestionError, acquire_panel, ingest_works
from research_trends.storage import FileStore, write_json


def test_transport_numeric_dtypes_do_not_change_fingerprint():
    a = pd.DataFrame({"rank": pd.Series([1, None], dtype="Int64")})
    b = pd.DataFrame({"rank": [1.0, np.nan]})
    assert analytic_fingerprint({"table": a}) == analytic_fingerprint({"table": b})


def test_reader_rejects_wrong_dataset_or_altered_values():
    frame = pd.DataFrame({"dataset_id": ["release"], "n": [10]})
    expected = {"name": "gold_topic_year", "rows": 1, "columns": ["n"],
                "fingerprint": analytic_fingerprint({"gold_topic_year": frame[["n"]]})}
    validate_table(frame, "release", expected)
    with pytest.raises(QueryError, match="selected dataset"):
        validate_table(frame, "other", expected)
    with pytest.raises(QueryError, match="fingerprint"):
        validate_table(frame.assign(n=11), "release", expected)


def test_optional_absence_is_different_from_failed_reads():
    class Reader:
        def read(self, *args):
            raise MissingTableError("missing")

    assert optional_tables(Reader(), ["gold_network_nodes"], "release") is None
    with pytest.raises(QueryError, match="required published"):
        optional_tables(Reader(), ["gold_network_nodes"], "release", {"gold_network_nodes": {}})

    class Failed:
        def read(self, *args):
            raise TimeoutError("warehouse unavailable")

    with pytest.raises(TimeoutError):
        optional_tables(Failed(), ["gold_network_nodes"], "release")


def test_shared_graph_reads_use_published_owner_rights_views():
    from research_trends.contracts import app_graph_views

    views = app_graph_views("`workspace`.`default`")
    assert len(views) == 4
    assert all("dataset_releases" in query and "t.dataset_id = r.dataset_id" in query for query in views.values())
    reader = WarehouseReader("warehouse", "workspace", "default", client=object())
    statements = []

    def query(sql, params):
        statements.append(sql)
        return pd.DataFrame({"dataset_id": [params["dataset_id"]]})

    reader.query = query
    reader.read("gold_network_nodes", "release")
    assert "research_trends_app_gold_network_nodes" in statements[0]
    assert "WHERE dataset_id = :dataset_id" in statements[0]


def test_a_topic_cannot_disappear_even_when_remaining_counts_reconcile():
    config = ProjectConfig()
    panel = pd.DataFrame({"topic_id": "T1", "topic_name": "One", "year": config.years,
                          "n": 10, "field_n": 10})
    with pytest.raises(ValueError, match="taxonomy"):
        validate_panel(panel, config, {"T1", "T2"})


def test_truncated_taxonomy_never_becomes_a_complete_panel(tmp_path):
    class Client:
        api_key = "test"

        def get(self, *args):
            return {"meta": {"count": 2, "next_cursor": None}, "results": [{"id": "T1"}]}

    with pytest.raises(IngestionError, match="Incomplete taxonomy"):
        acquire_panel(Client(), FileStore(tmp_path), "truncated", ProjectConfig())


def test_seeded_sample_resumes_after_a_committed_page(tmp_path):
    config = replace(ProjectConfig(), collection_mode="bounded", collection_limit=22,
                     metadata_selection="random", batch_pages=1)
    store = FileStore(tmp_path)
    write_json(store, "random/config.json", {"fingerprint": config.fingerprint})

    class Client:
        api_key = "test"

        def __init__(self, fail=False):
            self.fail, self.calls = fail, []

        def get(self, endpoint, params):
            assert "sort" not in params and "cursor" not in params
            assert params["sample"] == 2 and params["seed"] == 42
            year = int(params["filter"].split(",")[0].split(":")[1])
            page = params["page"]
            self.calls.append((year, page))
            if self.fail and page == 2:
                raise IngestionError("interrupted")
            return {"meta": {"count": 2}, "results": [{"id": f"W{year}{page}"}]}

    with pytest.raises(IngestionError, match="interrupted"):
        ingest_works(Client(fail=True), store, "random", config)
    resumed = Client()
    manifest = ingest_works(resumed, store, "random", config)
    assert (2015, 1) not in resumed.calls
    assert manifest["complete"] and manifest["records"] == 22
    assert manifest["selection_strategy"] == "random_within_year"


def test_report_generation_preserves_eda_and_graph_sections(tmp_path, monkeypatch):
    from research_trends.demo import demo_data
    from scripts import export_analysis_report as exporter

    frames, manifest = demo_data()
    manifest.pop("synthetic")
    manifest["pipeline_run_url"] = "https://example.test/fresh-run"
    manifest["metadata_records"] = 0
    manifest["validation"]["quality"].update(read=0, rejected=0, duplicates_removed=0, missing_doi=0, missing_title=0)

    class Reader:
        def __init__(self, *args):
            pass

        def release(self):
            return manifest

        def read(self, name, *args):
            return frames[name].copy()

    monkeypatch.setattr(exporter, "WarehouseReader", Reader)
    monkeypatch.setattr(exporter, "WorkspaceClient", lambda **kwargs: None)
    monkeypatch.setattr("sys.argv", ["export", "--output", str(tmp_path)])
    exporter.main()
    report = (tmp_path / "analysis_report.md").read_text(encoding="utf-8")
    assert "Declining topics and growth stability" in report
    assert "Topic network: communities and later growth" in report
    assert "co_assignment" in report and "citation" in report
    assert "22,000" not in report
    assert "https://example.test/fresh-run" in (tmp_path / "cloud_run.md").read_text(encoding="utf-8")
