from __future__ import annotations

import gzip
import hashlib
import json
import time
from dataclasses import asdict
from datetime import UTC, datetime

import httpx

from research_trends.config import ProjectConfig, dataset_id
from research_trends.storage import Store, read_json, write_json

WORK_FIELDS = "id,doi,display_name,publication_year,publication_date,type,is_retracted,primary_topic,topics,authorships,referenced_works,cited_by_count,updated_date"


class IngestionError(RuntimeError):
    pass


class RetryLater(IngestionError):
    """Checkpoint remains valid; resume after an API quota or long backoff."""


def utc_now() -> str:
    return datetime.now(UTC).isoformat()


def short_id(value) -> str | None:
    return str(value).rstrip("/").rsplit("/", 1)[-1] if value else None


class OpenAlexClient:
    def __init__(self, api_key: str | None = None, *, rate: float = 3, budget: float = .50,
                 transport=None, sleep=time.sleep, clock=time.monotonic):
        self.api_key = api_key
        self.rate, self.budget, self.spent = rate, budget, 0.0
        self.sleep, self.clock, self.last = sleep, clock, None
        self.http = httpx.Client(base_url="https://api.openalex.org", timeout=45, transport=transport,
                                 headers={"User-Agent": "ResearchLandscapeExplorer/0.1 (coursework)",
                                          **({"Authorization": f"Bearer {api_key}"} if api_key else {})})

    def close(self):
        self.http.close()

    def get(self, endpoint: str, params: dict) -> dict:
        if self.spent + .0001 > self.budget:
            raise RetryLater("Configured request budget reached. Resume with a new invocation after checking usage.")
        for attempt in range(6):
            if self.last is not None:
                delay = 1 / self.rate - (self.clock() - self.last)
                if delay > 0:
                    self.sleep(delay)
            self.last = self.clock()
            try:
                response = self.http.get(endpoint, params=params)
            except httpx.TransportError:
                if attempt == 5:
                    raise IngestionError("OpenAlex network request failed after retries") from None
                self.sleep(min(2 ** attempt, 16))
                continue
            if response.status_code == 429:
                try:
                    reason = response.json().get("reason", "")
                except ValueError:
                    reason = ""
                try:
                    delay = max(1, float(response.headers.get("Retry-After", 2 ** attempt)))
                except ValueError:
                    delay = 2 ** attempt
                if reason == "daily_budget" or delay > 60:
                    raise RetryLater(f"OpenAlex quota/backoff reached; retry after at least {int(delay)} seconds.")
                if attempt < 5:
                    self.sleep(delay)
                    continue
            if response.status_code >= 500 and attempt < 5:
                self.sleep(min(2 ** attempt, 16))
                continue
            if response.is_error:
                # Never include response URLs, request headers, or raw error bodies.
                raise IngestionError(f"OpenAlex returned HTTP {response.status_code} for {endpoint}")
            try:
                result = response.json()
            except ValueError:
                raise IngestionError("OpenAlex returned invalid JSON") from None
            self.spent += float(result.get("meta", {}).get("cost_usd", .0001) or 0)
            return result
        raise IngestionError("OpenAlex retry limit reached")


def _list_all(client, endpoint, params):
    cursor, seen = "*", set()
    expected, retrieved = None, 0
    while True:
        result = client.get(endpoint, {**params, "per_page": 100, "cursor": cursor})
        if "results" not in result:
            raise IngestionError("List response is missing results")
        count = result.get("meta", {}).get("count")
        if count is None or (expected is not None and count != expected):
            raise IngestionError("Taxonomy response is missing a stable total count")
        expected = count
        retrieved += len(result["results"])
        yield from result["results"]
        nxt = result.get("meta", {}).get("next_cursor")
        if not nxt:
            if retrieved != expected:
                raise IngestionError("Incomplete taxonomy listing; no panel will be constructed")
            break
        if nxt in seen or not result["results"]:
            raise IngestionError("Invalid or cycling pagination cursor")
        if not client.api_key:
            raise IngestionError("A verified OpenAlex API key is required to continue cursor paging")
        seen.add(cursor)
        cursor = nxt


def acquire_panel(client: OpenAlexClient, store: Store, run: str, config: ProjectConfig) -> dict:
    """Freeze and resume taxonomy + complete yearly group responses."""
    run = dataset_id(run)
    root = f"{run}/panel"
    config_key = f"{run}/config.json"
    if store.exists(config_key):
        if read_json(store, config_key)["fingerprint"] != config.fingerprint:
            raise IngestionError("Dataset ID already belongs to a different configuration")
    else:
        write_json(store, config_key, {"fingerprint": config.fingerprint, "config": asdict(config),
                                      "created_at": utc_now()})
    if store.exists(f"{root}/complete.json"):
        frozen = read_json(store, f"{root}/complete.json")
        if frozen.get("complete") and frozen["config_fingerprint"] == config.fingerprint:
            return frozen
    taxonomy_key = f"{root}/taxonomy.json"
    if store.exists(taxonomy_key):
        topics = read_json(store, taxonomy_key)["topics"]
    else:
        topics = []
        for subfield in config.subfields:
            topics.extend(_list_all(client, "/topics", {"filter": f"subfield.id:{subfield}",
                                                       "select": "id,display_name,description,subfield,field,domain"}))
        ids = [short_id(t["id"]) for t in topics]
        if len(ids) != len(set(ids)) or not ids:
            raise IngestionError("Taxonomy is empty or contains duplicate topics")
        if set(config.case_topics) - set(ids):
            raise IngestionError("A case-study topic is outside the frozen scope; review classification changes")
        write_json(store, taxonomy_key, {"topics": topics, "extracted_at": utc_now()})
    known = {short_id(t["id"]) for t in topics}
    records, observations = [], []
    for year in config.years:
        counts = {}
        reported_total = 0
        for subfield in config.subfields:
            key = f"{root}/year={year}/subfield={subfield}.json"
            if store.exists(key):
                frozen = read_json(store, key)
            else:
                params = {"filter": config.work_filter(year, subfield=subfield),
                          "group_by": "primary_topic.id", "per_page": 100, "cursor": "*"}
                response = client.get("/works", params)
                groups = list(response.get("group_by", []))
                total = response.get("meta", {}).get("count")
                seen = set()
                cursor = response.get("meta", {}).get("next_cursor")
                while cursor:
                    if cursor in seen:
                        raise IngestionError("Cycling aggregate cursor")
                    seen.add(cursor)
                    response = client.get("/works", {**params, "cursor": cursor})
                    groups.extend(response.get("group_by", []))
                    cursor = response.get("meta", {}).get("next_cursor")
                if total is None or sum(g["count"] for g in groups) != total:
                    raise IngestionError(f"Incomplete aggregate response for {year}/{subfield}; no zero filling performed")
                frozen = {"groups": groups, "count": total, "extracted_at": utc_now(), "filter": params["filter"]}
                write_json(store, key, frozen)
            reported_total += frozen["count"]
            observations.append({"year": year, "subfield_id": subfield, **frozen})
            for group in frozen["groups"]:
                topic = short_id(group["key"])
                if topic not in known or topic in counts:
                    raise IngestionError("Unknown or duplicate topic in aggregate response; refresh under a new dataset ID")
                counts[topic] = int(group["count"])
        if sum(counts.values()) != reported_total:
            raise IngestionError("Aggregate totals disagree")
        for topic in topics:
            tid = short_id(topic["id"])
            records.append({"topic_id": tid, "topic_name": topic["display_name"], "year": year,
                            "subfield_id": short_id(topic["subfield"]["id"]),
                            "n": counts.get(tid, 0), "field_n": reported_total})
    result = {"dataset_id": run, "config_fingerprint": config.fingerprint, "topics": topics,
              "records": records, "complete": True, "completed_at": utc_now(),
              "source": "OpenAlex primary-topic aggregate responses"}
    write_json(store, f"{root}/complete.json", result)
    return result


def reuse_panel(store: Store, source_run: str, target_run: str, config: ProjectConfig) -> dict:
    """Reuse a frozen population panel only when its population definition matches."""
    from dataclasses import fields

    source_run, target_run = dataset_id(source_run), dataset_id(target_run)
    source_config = read_json(store, f"{source_run}/config.json")["config"]
    accepted = {f.name for f in fields(ProjectConfig)}
    previous = ProjectConfig(**{k: tuple(v) if isinstance(v, list) else v for k, v in source_config.items() if k in accepted})
    for name in ("start_year", "end_year", "subfields", "work_types", "exclude_retracted"):
        if getattr(previous, name) != getattr(config, name):
            raise IngestionError(f"Cannot reuse a panel with a different {name}")
    source = read_json(store, f"{source_run}/panel/complete.json")
    if not source.get("complete"):
        raise IngestionError("Source panel is incomplete")
    target = {**source, "dataset_id": target_run, "config_fingerprint": config.fingerprint,
              "reused_from_dataset": source_run, "source_config_fingerprint": source["config_fingerprint"]}
    write_json(store, f"{target_run}/config.json", {"fingerprint": config.fingerprint, "config": asdict(config),
                                                  "created_at": utc_now()})
    write_json(store, f"{target_run}/panel/taxonomy.json", {"topics": source["topics"], "extracted_at": source["completed_at"]})
    write_json(store, f"{target_run}/panel/complete.json", target)
    return target


def ingest_works(client: OpenAlexClient, store: Store, run: str, config: ProjectConfig,
                 *, max_pages: int | None = None) -> dict:
    """Write <= batch_pages pages per immutable data batch; commit cursor last."""
    run = dataset_id(run)
    if max_pages is None and not client.api_key:
        raise IngestionError("Full extraction requires a verified OpenAlex API key")
    config_key = f"{run}/config.json"
    if not store.exists(config_key) or read_json(store, config_key)["fingerprint"] != config.fingerprint:
        raise IngestionError("Acquire the panel first with the same dataset configuration")
    total, pages_used, partition_results = 0, 0, []
    random_selection = config.collection_mode == "bounded" and config.metadata_selection == "random"
    quotient, remainder = divmod(config.collection_limit, len(config.years))
    for year_index, year in enumerate(config.years):
        target = quotient + (year_index < remainder) if config.collection_mode == "bounded" else None
        commits_prefix = f"{run}/commits/year={year}"
        commits = [read_json(store, key) for key in store.list(commits_prefix) if key.endswith(".json")]
        commits.sort(key=lambda x: x["batch_index"])
        cursor, batch_index, partition_count, complete = "1" if random_selection else "*", 0, 0, False
        seen_cursors, seen_ids = {cursor}, set()
        for commit in commits:
            if commit["batch_index"] != batch_index or commit["start_cursor"] != cursor:
                raise IngestionError("Broken checkpoint chain")
            durable_data = store.read(commit["data_key"])
            if hashlib.sha256(durable_data).hexdigest() != commit["sha256"]:
                raise IngestionError("Committed batch checksum mismatch")
            if random_selection:
                for line in gzip.decompress(durable_data).splitlines():
                    work_id = json.loads(line)["id"]
                    if work_id in seen_ids:
                        raise IngestionError("Duplicate work in committed random sample")
                    seen_ids.add(work_id)
            cursor, complete = commit["next_cursor"], commit["complete"]
            partition_count += commit["records"]
            batch_index += 1
            if cursor:
                seen_cursors.add(cursor)
        while not complete and (max_pages is None or pages_used < max_pages):
            start_cursor = cursor
            works, page_counts = [], []
            for _ in range(config.batch_pages):
                if max_pages is not None and pages_used >= max_pages:
                    break
                params = {"filter": config.work_filter(year, case=config.collection_mode == "complete_cases",
                                                       subfield="|".join(config.subfields) if config.collection_mode == "bounded" else None),
                          "select": WORK_FIELDS, "per_page": 100}
                if random_selection:
                    params.update(sample=target, seed=config.sampling_seed, page=int(cursor))
                else:
                    params["cursor"] = cursor
                if target is not None and not random_selection:
                    params["sort"] = "publication_date:asc"
                response = client.get("/works", params)
                if "results" not in response or (not random_selection and "next_cursor" not in response.get("meta", {})):
                    raise IngestionError("Work response is missing pagination fields")
                rows = response["results"]
                if random_selection:
                    if response.get("meta", {}).get("count") != target:
                        raise IngestionError("Random sample response does not match the requested annual size")
                    ids = [row.get("id") for row in rows]
                    if None in ids or len(ids) != len(set(ids)) or seen_ids.intersection(ids):
                        raise IngestionError("Random sample contains duplicate/missing work IDs; restart under a new dataset ID")
                    seen_ids.update(ids)
                    nxt = str(int(cursor) + 1) if partition_count + len(works) + len(rows) < target else None
                else:
                    nxt = response["meta"]["next_cursor"]
                if nxt and (nxt in seen_cursors or not rows):
                    raise IngestionError("Invalid or repeated work cursor")
                if target is not None:
                    rows = rows[:max(0, target - partition_count - len(works))]
                works.extend(rows)
                page_counts.append(len(rows))
                pages_used += 1
                reached_target = target is not None and partition_count + len(works) >= target
                complete = not nxt or reached_target
                cursor = nxt
                if complete:
                    break
                seen_cursors.add(nxt)
            raw = b"".join((json.dumps(w, ensure_ascii=False, separators=(",", ":")) + "\n").encode() for w in works)
            compressed = gzip.compress(raw, mtime=0)
            data_key = f"{run}/works/year={year}/batch-{batch_index:06d}.jsonl.gz"
            store.write(data_key, compressed)
            commit = {"batch_index": batch_index, "data_key": data_key,
                      "sha256": hashlib.sha256(compressed).hexdigest(), "records": len(works),
                      "page_counts": page_counts, "start_cursor": start_cursor, "next_cursor": cursor,
                      "pagination": "page" if random_selection else "cursor",
                      "complete": complete, "committed_at": utc_now()}
            write_json(store, f"{commits_prefix}/batch-{batch_index:06d}.json", commit)
            partition_count += len(works)
            batch_index += 1
        total += partition_count
        if target is not None and complete and partition_count < target:
            raise IngestionError(f"Source exhausted below the bounded target for {year}; cannot declare the planned collection complete")
        partition_results.append({"year": year, "records": partition_count, "complete": complete, "target": target})
        if max_pages is not None and pages_used >= max_pages:
            break
    full = len(partition_results) == len(config.years) and all(p["complete"] for p in partition_results)
    panel_key = f"{run}/panel/complete.json"
    if store.exists(panel_key):
        population = {}
        for row in read_json(store, panel_key)["records"]:
            population[row["year"]] = population.get(row["year"], 0) + row["n"]
        for partition in partition_results:
            count = population[partition["year"]]
            partition["population_records"] = count
            partition["sampling_fraction" if random_selection else "coverage_fraction"] = partition["records"] / count
    result = {"dataset_id": run, "records": total, "partitions": partition_results,
              "complete": full, "sample": max_pages is not None, "updated_at": utc_now(),
              "collection_mode": config.collection_mode, "population_complete": config.collection_mode == "complete_cases",
              "selection_strategy": "random_within_year" if random_selection else "publication_date" if config.collection_mode == "bounded" else "complete_cases",
              "sampling_seed": config.sampling_seed if random_selection else None,
              "selection": f"seeded random sample within each year (seed={config.sampling_seed}); annual quotas, not a uniform population sample" if random_selection else "earliest publication dates per year; bounded, not representative" if config.collection_mode == "bounded" else "complete case-topic extraction"}
    write_json(store, f"{run}/works_manifest.json", result)
    return result
