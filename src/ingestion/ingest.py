"""Ingest selected OpenAlex Works as versioned Parquet batches."""

from __future__ import annotations

import argparse
import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pyarrow as pa
import pyarrow.parquet as pq
import requests
import yaml
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
CONFIG_PATH = ROOT / "config" / "config.yaml"
SELECT_FIELDS = (
    "id,publication_year,publication_date,title,doi,type,cited_by_count,"
    "authorships,primary_topic,topics,referenced_works,"
    "countries_distinct_count,institutions_distinct_count"
)
WORKS_SCHEMA = pa.schema(
    [
        pa.field("work_id", pa.string()),
        pa.field("year", pa.int32()),
        pa.field("publication_date", pa.string()),
        pa.field("title", pa.string()),
        pa.field("doi", pa.string()),
        pa.field("work_type", pa.string()),
        pa.field("cited_by_count", pa.int32()),
        pa.field("author_ids", pa.list_(pa.string())),
        pa.field("institution_ids", pa.list_(pa.string())),
        pa.field("topic_ids", pa.list_(pa.string())),
        pa.field("primary_topic_id", pa.string()),
        pa.field("referenced_works", pa.list_(pa.string())),
        pa.field("countries_distinct_count", pa.int32()),
        pa.field("institutions_distinct_count", pa.int32()),
        pa.field("raw_record", pa.string()),
    ]
)


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def load_settings() -> dict[str, Any]:
    with CONFIG_PATH.open(encoding="utf-8") as config_file:
        settings = yaml.safe_load(config_file)
    if not isinstance(settings, dict):
        raise ValueError(f"Expected a mapping in {CONFIG_PATH}")
    return settings


def compact_id(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    return value.rstrip("/").rsplit("/", 1)[-1] or None


def flatten_work(record: dict[str, Any]) -> dict[str, Any]:
    authorship_ids: set[str] = set()
    institution_ids: set[str] = set()
    for authorship in record.get("authorships") or []:
        author = authorship.get("author") or {}
        if compact_id(author.get("id")):
            authorship_ids.add(compact_id(author["id"]))
        for institution in authorship.get("institutions") or []:
            institution_id = compact_id(institution.get("id"))
            if institution_id:
                institution_ids.add(institution_id)

    topic_ids = []
    for topic in record.get("topics") or []:
        topic_id = compact_id(topic.get("id"))
        if topic_id and topic_id not in topic_ids:
            topic_ids.append(topic_id)

    referenced = []
    for work_id in record.get("referenced_works") or []:
        compact = compact_id(work_id)
        if compact and compact not in referenced:
            referenced.append(compact)

    work_id = compact_id(record.get("id"))
    primary_topic = record.get("primary_topic") or {}
    doi = record.get("doi")
    return {
        "work_id": work_id,
        "year": record.get("publication_year"),
        "publication_date": record.get("publication_date"),
        "title": record.get("title") or record.get("display_name"),
        "doi": doi,
        "work_type": record.get("type"),
        "cited_by_count": record.get("cited_by_count"),
        "author_ids": sorted(authorship_ids),
        "institution_ids": sorted(institution_ids),
        "topic_ids": topic_ids,
        "primary_topic_id": compact_id(primary_topic.get("id")),
        "referenced_works": referenced,
        "countries_distinct_count": record.get("countries_distinct_count"),
        "institutions_distinct_count": record.get("institutions_distinct_count"),
        "raw_record": json.dumps(record, ensure_ascii=False, separators=(",", ":")),
    }


def get_json(
    session: requests.Session,
    params: dict[str, str | int],
    timeout: int,
    max_retries: int,
    backoff_seconds: float,
) -> dict[str, Any]:
    for attempt in range(max_retries + 1):
        try:
            response = session.get(
                "https://api.openalex.org/works",
                params=params,
                timeout=timeout,
            )
            if response.status_code == 429 or response.status_code >= 500:
                if attempt == max_retries:
                    response.raise_for_status()
                delay_header = response.headers.get("Retry-After")
                delay = float(delay_header) if delay_header else backoff_seconds * (2**attempt)
                time.sleep(delay)
                continue
            response.raise_for_status()
            payload = response.json()
            if not isinstance(payload, dict):
                raise RuntimeError("OpenAlex returned a non-object JSON response")
            return payload
        except requests.RequestException:
            if attempt == max_retries:
                raise
            time.sleep(backoff_seconds * (2**attempt))
    raise RuntimeError("OpenAlex request retry loop ended unexpectedly")


class IngestionRun:
    def __init__(
        self,
        settings: dict[str, Any],
        mailto: str,
        api_key: str,
        limit: int,
        batch_size: int,
        resume: bool,
    ) -> None:
        self.settings = settings
        self.mailto = mailto
        self.api_key = api_key
        self.limit = limit
        self.batch_size = batch_size
        self.resume = resume

        self.raw_dir = ROOT / settings["paths"]["raw"]
        self.logs_dir = ROOT / settings["paths"]["logs"]
        self.checkpoint_path = self.logs_dir / "ingestion_checkpoint.json"
        self.log_path = self.logs_dir / "ingestion.jsonl"
        self.report_path = ROOT / "docs" / "ingestion_report.md"
        self.raw_dir.mkdir(parents=True, exist_ok=True)
        self.logs_dir.mkdir(parents=True, exist_ok=True)

    def log(self, event: str, **values: Any) -> None:
        record = {"timestamp": utc_now(), "event": event, **values}
        with self.log_path.open("a", encoding="utf-8") as log_file:
            log_file.write(json.dumps(record, ensure_ascii=False) + "\n")

    def load_checkpoint(self) -> dict[str, Any]:
        if self.resume and self.checkpoint_path.exists():
            with self.checkpoint_path.open(encoding="utf-8") as checkpoint_file:
                return json.load(checkpoint_file)
        return {
            "cursor": "*",
            "current_year": None,
            "batch_number": 0,
            "total_records": 0,
            "status": "ready",
            "started_at": utc_now(),
            "updated_at": utc_now(),
        }

    def save_checkpoint(self, checkpoint: dict[str, Any]) -> None:
        temporary = self.checkpoint_path.with_suffix(".json.tmp")
        with temporary.open("w", encoding="utf-8") as checkpoint_file:
            json.dump(checkpoint, checkpoint_file, ensure_ascii=False, indent=2)
        temporary.replace(self.checkpoint_path)

    def existing_ids(self) -> set[str]:
        work_ids: set[str] = set()
        for parquet_path in sorted(self.raw_dir.glob("works_*.parquet")):
            table = pq.read_table(parquet_path, columns=["work_id"])
            work_ids.update(table.column("work_id").to_pylist())
        return work_ids

    def existing_year_counts(self) -> tuple[set[str], dict[int, int]]:
        work_ids: set[str] = set()
        counts: dict[int, int] = {}
        for parquet_path in sorted(self.raw_dir.glob("works_*.parquet")):
            table = pq.read_table(parquet_path, columns=["work_id", "year"])
            for work_id, year in zip(
                table.column("work_id").to_pylist(),
                table.column("year").to_pylist(),
            ):
                if work_id not in work_ids:
                    work_ids.add(work_id)
                    if isinstance(year, int):
                        counts[year] = counts.get(year, 0) + 1
        return work_ids, counts

    def write_batch(
        self,
        records: list[dict[str, Any]],
        batch_number: int,
    ) -> tuple[Path, int]:
        path = self.raw_dir / f"works_{batch_number:06d}.parquet"
        table = pa.Table.from_pylist(records, schema=WORKS_SCHEMA)
        pq.write_table(table, path, compression="snappy")
        return path, table.num_rows

    def run(self) -> dict[str, Any]:
        checkpoint = self.load_checkpoint()
        batch_number = int(checkpoint["batch_number"])
        total_records = int(checkpoint["total_records"])
        seen_ids = self.existing_ids() if self.resume else set()
        existing_counts: dict[int, int] = {}
        if self.resume:
            _, existing_counts = self.existing_year_counts()
        pending: list[dict[str, Any]] = []
        self.log(
            "ingestion_started",
            limit=self.limit,
            batch_size=self.batch_size,
            resume=self.resume,
        )
        checkpoint["status"] = "running"
        checkpoint["updated_at"] = utc_now()
        self.save_checkpoint(checkpoint)

        openalex = self.settings["openalex"]
        project = self.settings["project"]
        subfields = "|".join(
            subfield.lstrip("S")
            for subfield in project["subfield_ids"]
        )
        years = list(range(project["year_start"], project["year_end"] + 1))
        quotient, remainder = divmod(self.limit, len(years))
        year_targets = {
            year: quotient + (1 if index < remainder else 0)
            for index, year in enumerate(years)
        }
        first_count: int | None = None
        matching_counts: dict[int, int] = {}
        resume_year = checkpoint.get("current_year")
        with requests.Session() as session:
            for year in years:
                if resume_year is not None and year < int(resume_year):
                    continue
                year_records = (
                    existing_counts.get(year, 0)
                    if resume_year is not None and year == int(resume_year)
                    else 0
                )
                year_target = year_targets[year]
                cursor = (
                    checkpoint["cursor"]
                    if resume_year is not None and year == int(resume_year)
                    else "*"
                )
                params: dict[str, str | int] = {
                    "filter": (
                        f"primary_topic.subfield.id:{subfields},"
                        f"publication_year:{year}"
                    ),
                    "per-page": int(openalex["page_size"]),
                    "cursor": cursor,
                    "sort": "publication_date:asc",
                    "select": SELECT_FIELDS,
                    "mailto": self.mailto,
                    "api_key": self.api_key,
                }

                while year_records < year_target and total_records < self.limit:
                    payload = get_json(
                        session,
                        params,
                        int(openalex["request_timeout_seconds"]),
                        int(openalex["max_retries"]),
                        float(openalex["retry_backoff_seconds"]),
                    )
                    meta = payload["meta"]
                    if year not in matching_counts:
                        matching_counts[year] = int(meta["count"])
                    first_count = sum(matching_counts.values())

                    unique_added = 0
                    for source_record in payload["results"]:
                        work = flatten_work(source_record)
                        work_id = work["work_id"]
                        if not work_id or work_id in seen_ids:
                            continue
                        seen_ids.add(work_id)
                        pending.append(work)
                        unique_added += 1
                        year_records += 1
                        total_records += 1
                        if year_records >= year_target or total_records >= self.limit:
                            break

                    if unique_added:
                        self.log(
                            "page_collected",
                            year=year,
                            cursor_used=str(params["cursor"]),
                            unique_records=unique_added,
                            year_records=year_records,
                            total_records=total_records,
                        )

                    next_cursor = meta.get("next_cursor")
                    cursor = str(next_cursor) if next_cursor is not None else "*"
                    params["cursor"] = cursor
                    checkpoint.update(
                        {
                            "cursor": cursor,
                            "current_year": year,
                            "batch_number": batch_number,
                            "total_records": total_records,
                            "status": "running",
                            "updated_at": utc_now(),
                        }
                    )
                    self.save_checkpoint(checkpoint)

                    if pending and len(pending) >= self.batch_size:
                        batch_number += 1
                        path, rows = self.write_batch(
                            pending[: self.batch_size],
                            batch_number,
                        )
                        pending = pending[self.batch_size :]
                        checkpoint.update(
                            {
                                "cursor": cursor,
                                "current_year": year,
                                "batch_number": batch_number,
                                "total_records": total_records,
                                "status": "running",
                                "updated_at": utc_now(),
                            }
                        )
                        self.save_checkpoint(checkpoint)
                        self.log(
                            "batch_written",
                            path=str(path.relative_to(ROOT)),
                            rows=rows,
                            year=year,
                            total_records=total_records,
                            cursor=cursor,
                        )

                    if next_cursor is None:
                        break
                    time.sleep(0.1)

        if pending:
            batch_number += 1
            path, rows = self.write_batch(pending, batch_number)
            self.log(
                "batch_written",
                path=str(path.relative_to(ROOT)),
                rows=rows,
                total_records=total_records,
                cursor=cursor,
            )

        checkpoint.update(
            {
                "cursor": cursor or "*",
                "batch_number": batch_number,
                "total_records": total_records,
                "status": "completed",
                "updated_at": utc_now(),
            }
        )
        self.save_checkpoint(checkpoint)
        self.log(
            "ingestion_completed",
            total_records=total_records,
            matching_records=first_count,
            batch_count=batch_number,
            status=checkpoint["status"],
        )
        self.write_report(first_count, batch_number)
        return checkpoint

    def write_report(self, matching_records: int | None, batch_count: int) -> None:
        project = self.settings["project"]
        subfields = ", ".join(project["subfield_ids"])
        checkpoint = json.loads(self.checkpoint_path.read_text(encoding="utf-8"))
        lines = [
            "# OpenAlex ingestion report",
            "",
            f"- Retrieval date: {datetime.now(timezone.utc).date().isoformat()}",
            f"- Scope: publication years {project['year_start']}–{project['year_end']}",
            f"- OpenAlex subfields: {subfields}",
            f"- Matching corpus reported by OpenAlex: "
            f"{matching_records:,}" if matching_records is not None else
            "- Matching corpus reported by OpenAlex: unavailable",
            f"- Records collected: {checkpoint['total_records']:,}",
            f"- Parquet batches: {batch_count}",
            f"- Output: `data/raw/works_*.parquet`",
            f"- Status: {checkpoint['status']}",
            "",
            "## Limitations",
            "",
            "- This is a bounded API extraction, not a full OpenAlex snapshot.",
            "- Citation counts are current-at-retrieval values and must not be used "
            "as historical features.",
            "- A work can have multiple topic assignments; topic data is preserved "
            "as a list.",
            "- API coverage, topic assignments, and source metadata may change.",
            "- Basic resumption avoids already-written Parquet batches and repeats "
            "only deduplicated work IDs.",
            "",
        ]
        self.report_path.write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--limit",
        type=int,
        help="Maximum unique works to collect; default comes from config.",
    )
    parser.add_argument(
        "--batch-size",
        type=int,
        default=1000,
        help="Unique works per raw Parquet file (default: 1000).",
    )
    parser.add_argument(
        "--no-resume",
        action="store_true",
        help="Start from a fresh cursor and do not read the previous checkpoint.",
    )
    args = parser.parse_args()
    if args.batch_size <= 0:
        parser.error("--batch-size must be positive")

    load_dotenv(ROOT / ".env")
    mailto = os.getenv("OPENALEX_MAILTO", "").strip()
    api_key = os.getenv("OPENALEX_API_KEY", "").strip()
    if not mailto or "@" not in mailto:
        parser.error("Set OPENALEX_MAILTO in the local .env file")
    if not api_key:
        parser.error("Set OPENALEX_API_KEY in the local .env file for cursor paging")

    settings = load_settings()
    limit = args.limit
    if limit is None:
        limit = int(settings["openalex"].get("collection_limit", 100000))
    if limit <= 0:
        parser.error("--limit must be positive")

    run = IngestionRun(
        settings=settings,
        mailto=mailto,
        api_key=api_key,
        limit=limit,
        batch_size=args.batch_size,
        resume=not args.no_resume,
    )
    checkpoint = run.run()
    print(
        f"Ingestion {checkpoint['status']}: "
        f"{checkpoint['total_records']:,} unique works, "
        f"{checkpoint['batch_number']} batch(es)."
    )
