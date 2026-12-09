"""Download a small, year-stratified OpenAlex Works sample for development."""

from __future__ import annotations

import argparse
import gzip
import json
import os
import time
from pathlib import Path
from typing import Any

import requests
import yaml
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
CONFIG_PATH = ROOT / "config" / "config.yaml"
API_URL = "https://api.openalex.org/works"
SELECT_FIELDS = (
    "id,publication_year,publication_date,title,doi,type,cited_by_count,"
    "authorships,topics,referenced_works"
)


def load_settings() -> dict[str, Any]:
    with CONFIG_PATH.open(encoding="utf-8") as config_file:
        settings = yaml.safe_load(config_file)
    if not isinstance(settings, dict):
        raise ValueError(f"Expected a mapping in {CONFIG_PATH}")
    return settings


def get_json(
    session: requests.Session,
    params: dict[str, str | int],
    timeout: int,
    max_retries: int,
    backoff_seconds: float,
) -> dict[str, Any]:
    params = dict(params)
    api_key = params.pop("api_key", None)
    if api_key:
        session.headers.update({"Authorization": f"Bearer {api_key}"})
    for attempt in range(max_retries + 1):
        try:
            response = session.get(API_URL, params=params, timeout=timeout)
            if response.status_code == 429 or response.status_code >= 500:
                if attempt == max_retries:
                    response.raise_for_status()
                retry_after = response.headers.get("Retry-After")
                delay = float(retry_after) if retry_after else backoff_seconds * (2**attempt)
                time.sleep(delay)
                continue
            response.raise_for_status()
            return response.json()
        except requests.RequestException:
            if attempt == max_retries:
                raise
            time.sleep(backoff_seconds * (2**attempt))
    raise RuntimeError("OpenAlex request retry loop ended unexpectedly")


def check_access(settings: dict[str, Any], mailto: str, api_key: str | None) -> None:
    openalex = settings["openalex"]
    params: dict[str, str | int] = {
        "filter": "publication_year:2020,topics.id:T12072",
        "per-page": 1,
        "mailto": mailto,
    }
    if api_key:
        params["api_key"] = api_key

    with requests.Session() as session:
        result = get_json(
            session,
            params,
            openalex["request_timeout_seconds"],
            openalex["max_retries"],
            openalex["retry_backoff_seconds"],
        )

    meta = result["meta"]
    print(
        "OpenAlex access OK: "
        f"HTTP request succeeded; {meta['count']:,} works match "
        "publication_year=2020 and topic=T12072."
    )
    print(
        "Anonymous basic pagination is limited to 10,000 results per query; "
        "cursor paging beyond the first page requires an active API key."
    )


def year_targets(years: list[int], limit: int) -> dict[int, int]:
    quotient, remainder = divmod(limit, len(years))
    return {
        year: quotient + (1 if index < remainder else 0)
        for index, year in enumerate(years)
    }


def fetch_year(
    session: requests.Session,
    year: int,
    target: int,
    topic_ids: list[str],
    mailto: str,
    api_key: str | None,
    openalex: dict[str, Any],
) -> list[dict[str, Any]]:
    page_size = int(openalex["page_size"])
    max_page = 10_000 // page_size
    topic_filter = "|".join(topic_ids)
    params: dict[str, str | int] = {
        "filter": f"publication_year:{year},topics.id:{topic_filter}",
        "per-page": page_size,
        "page": 1,
        "sort": "publication_date:asc",
        "select": SELECT_FIELDS,
        "mailto": mailto,
    }
    if api_key:
        params["api_key"] = api_key

    records: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    with_count: int | None = None
    for page in range(1, max_page + 1):
        params["page"] = page
        payload = get_json(
            session,
            params,
            openalex["request_timeout_seconds"],
            openalex["max_retries"],
            openalex["retry_backoff_seconds"],
        )
        meta = payload["meta"]
        with_count = int(meta["count"])
        if with_count < target:
            raise RuntimeError(
                f"Only {with_count} matching works are available for {year}; "
                f"{target} were requested."
            )

        for record in payload["results"]:
            work_id = record["id"]
            if work_id not in seen_ids:
                seen_ids.add(work_id)
                records.append(record)
                if len(records) == target:
                    break

        if len(records) == target:
            break
        time.sleep(0.1)

    if len(records) != target:
        raise RuntimeError(
            f"Collected {len(records)} unique works for {year}, expected {target}. "
            f"The basic paging limit is {max_page} pages."
        )
    print(f"{year}: collected {len(records):,} of {with_count:,} matching works")
    return records


def write_sample(
    output_path: Path,
    years: list[int],
    targets: dict[int, int],
    topic_ids: list[str],
    mailto: str,
    api_key: str | None,
    openalex: dict[str, Any],
) -> int:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = output_path.with_name(output_path.name + ".tmp")
    total = 0
    try:
        with requests.Session() as session, gzip.open(
            temporary_path, "wt", encoding="utf-8", newline="\n"
        ) as output_file:
            for year in years:
                records = fetch_year(
                    session,
                    year,
                    targets[year],
                    topic_ids,
                    mailto,
                    api_key,
                    openalex,
                )
                for record in records:
                    output_file.write(json.dumps(record, ensure_ascii=False) + "\n")
                    total += 1
        temporary_path.replace(output_path)
    finally:
        if temporary_path.exists():
            temporary_path.unlink()
    return total


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--limit", type=int, default=5_000)
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("data/sample/openalex_works_sample.jsonl.gz"),
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Make a small filtered request and report API access and limits.",
    )
    args = parser.parse_args()
    if args.limit <= 0 or args.limit > 10_000:
        parser.error("--limit must be between 1 and 10,000 for basic pagination")

    load_dotenv(ROOT / ".env")
    mailto = os.getenv("OPENALEX_MAILTO", "").strip()
    if not mailto or "@" not in mailto or mailto.endswith("@example.com"):
        parser.error("Set a real OPENALEX_MAILTO address in the local .env file")

    settings = load_settings()
    openalex = settings["openalex"]
    api_key = os.getenv("OPENALEX_API_KEY", "").strip() or None
    if args.check:
        check_access(settings, mailto, api_key)
        return

    project = settings["project"]
    years = list(range(project["year_start"], project["year_end"] + 1))
    if args.limit < len(years):
        parser.error("--limit must provide at least one record per configured year")
    topic_ids = openalex["sample_topic_ids"]
    targets = year_targets(years, args.limit)
    output_path = args.output if args.output.is_absolute() else ROOT / args.output
    total = write_sample(
        output_path,
        years,
        targets,
        topic_ids,
        mailto,
        api_key,
        openalex,
    )
    print(f"Wrote {total:,} raw records to {output_path.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
