import gzip
import json
from dataclasses import replace

import httpx
import pytest

from research_trends.config import ProjectConfig
from research_trends.openalex import IngestionError, OpenAlexClient, RetryLater, acquire_panel, ingest_works
from research_trends.storage import FileStore, read_json, write_json


def client_for(handler):
    return OpenAlexClient("test-not-a-real-key", transport=httpx.MockTransport(handler), sleep=lambda _: None)


def test_transient_error_is_retried():
    calls = []

    def response(request):
        calls.append(request)
        return httpx.Response(503) if len(calls) == 1 else httpx.Response(200, json={"meta": {"cost_usd": .0001}, "results": []})

    client = client_for(response)
    assert client.get("/works", {})["results"] == []
    assert len(calls) == 2
    assert calls[0].headers["Authorization"] == "Bearer test-not-a-real-key"
    assert "test-not-a-real-key" not in str(calls[0].url)


def test_daily_quota_exits_without_busy_retry():
    client = client_for(lambda _: httpx.Response(429, json={"reason": "daily_budget"}))
    with pytest.raises(RetryLater):
        client.get("/works", {})


def test_http_errors_never_echo_credentials():
    client = client_for(lambda _: httpx.Response(403, json={"message": "test-not-a-real-key"}))
    with pytest.raises(IngestionError) as error:
        client.get("/works", {})
    assert "test-not-a-real-key" not in str(error.value)


class WorkClient:
    api_key = "test"

    def __init__(self, fail=False):
        self.fail = fail
        self.calls = []

    def get(self, endpoint, params):
        year = int(params["filter"].split(",")[0].split(":")[1])
        cursor = params["cursor"]
        self.calls.append((year, cursor))
        if year == 2015:
            if cursor == "*":
                return {"meta": {"next_cursor": "second"}, "results": [{"id": "W1"}]}
            if self.fail:
                raise IngestionError("Simulated interruption")
            return {"meta": {"next_cursor": None}, "results": [{"id": "W2"}]}
        return {"meta": {"next_cursor": None}, "results": []}


def prepared(tmp_path):
    config = replace(ProjectConfig(), batch_pages=1)
    store = FileStore(tmp_path)
    write_json(store, "test/config.json", {"fingerprint": config.fingerprint})
    return config, store


def test_resume_after_interruption(tmp_path):
    config, store = prepared(tmp_path)
    with pytest.raises(IngestionError):
        ingest_works(WorkClient(fail=True), store, "test", config)
    resumed = WorkClient()
    result = ingest_works(resumed, store, "test", config)
    assert result["complete"] and result["records"] == 2
    assert (2015, "*") not in resumed.calls
    records = []
    for key in store.list("test/works"):
        records.extend(json.loads(line) for line in gzip.decompress(store.read(key)).splitlines())
    assert [r["id"] for r in records] == ["W1", "W2"]


def test_damaged_committed_batch_blocks_resume(tmp_path):
    config, store = prepared(tmp_path)
    ingest_works(WorkClient(), store, "test", config)
    store.write("test/works/year=2015/batch-000000.jsonl.gz", b"corrupt")
    with pytest.raises(IngestionError, match="checksum"):
        ingest_works(WorkClient(), store, "test", config)


def test_sample_remains_explicitly_incomplete(tmp_path):
    config, store = prepared(tmp_path)
    result = ingest_works(WorkClient(), store, "test", config, max_pages=1)
    assert result["sample"] and not result["complete"]
    assert read_json(store, "test/works_manifest.json")["sample"]


def test_cursor_cycle_is_rejected(tmp_path):
    config, store = prepared(tmp_path)
    client = WorkClient()
    client.get = lambda *args: {"meta": {"next_cursor": "*"}, "results": [{"id": "W1"}]}
    with pytest.raises(IngestionError, match="cursor"):
        ingest_works(client, store, "test", config)


def test_aggregate_gap_never_becomes_zero(tmp_path):
    config = replace(ProjectConfig(), subfields=("1702",), case_topics=("T1",))

    class PanelClient:
        api_key = "test"

        def get(self, endpoint, params):
            if endpoint == "/topics":
                return {"meta": {"next_cursor": None, "count": 1}, "results": [
                    {"id": "T1", "display_name": "One", "subfield": {"id": "1702"}}]}
            return {"meta": {"count": 10}, "group_by": [{"key": "T1", "count": 9}]}

    store = FileStore(tmp_path)
    with pytest.raises(IngestionError, match="Incomplete aggregate"):
        acquire_panel(PanelClient(), store, "test", config)
    assert not store.exists("test/panel/complete.json")


def test_storage_traversal_rejected(tmp_path):
    store = FileStore(tmp_path)
    with pytest.raises(ValueError):
        store.write("../outside", b"data")


def test_bounded_collection_is_not_marked_population_complete(tmp_path):
    config = replace(ProjectConfig(), collection_mode="bounded", collection_limit=11, batch_pages=1)
    store = FileStore(tmp_path)
    write_json(store, "test/config.json", {"fingerprint": config.fingerprint})

    class BoundedClient:
        api_key = "test"

        def get(self, endpoint, params):
            assert "primary_topic.subfield.id:1702|1707" in params["filter"]
            year = int(params["filter"].split(",")[0].split(":")[1])
            return {"meta": {"next_cursor": f"more-{year}"},
                    "results": [{"id": f"W{year}1"}, {"id": f"W{year}2"}]}

    result = ingest_works(BoundedClient(), store, "test", config)
    assert result["complete"] and result["records"] == 11
    assert not result["population_complete"]
    assert all(p["records"] == p["target"] == 1 for p in result["partitions"])
