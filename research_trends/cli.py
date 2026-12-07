from __future__ import annotations

import argparse
import json
import os

from research_trends.analysis import analytic_fingerprint
from research_trends.config import ProjectConfig
from research_trends.openalex import OpenAlexClient, acquire_panel, ingest_works
from research_trends.storage import VolumeAPIStore


def main():
    parser = argparse.ArgumentParser(description="Research Landscape cloud pipeline utilities")
    parser.add_argument("command", choices=["check-config", "probe", "external-ingest", "self-check"])
    parser.add_argument("--config", default="config/config.yaml")
    parser.add_argument("--dataset-id")
    parser.add_argument("--volume-root", help="/Volumes/catalog/schema/raw; no persistent local dataset")
    parser.add_argument("--max-pages", type=int, help="Explicit incomplete smoke run; never publishable")
    args = parser.parse_args()
    config = ProjectConfig.load(args.config)
    if args.command == "check-config":
        print(json.dumps({"valid": True, "fingerprint": config.fingerprint}))
        return
    if args.command == "self-check":
        from research_trends.demo import demo_data

        frames, manifest = demo_data()
        assert analytic_fingerprint(frames) == manifest["fingerprint"]
        print(json.dumps({"synthetic_self_check": "passed", "topics": manifest["panel_topics"]}))
        return
    client = OpenAlexClient(os.environ.get("OPENALEX_API_KEY"), rate=config.requests_per_second,
                           budget=config.request_budget_usd)
    try:
        if args.command == "probe":
            result = client.get("/works", {"filter": config.work_filter(config.end_year, case=True),
                                            "per_page": 1, "select": "id,publication_year,primary_topic"})
            print(json.dumps({"reachable": True, "matching_works": result["meta"]["count"],
                              "authenticated": bool(client.api_key), "cost_usd": client.spent}))
        else:
            if not args.volume_root or not args.dataset_id:
                parser.error("external-ingest requires --volume-root and --dataset-id")
            store = VolumeAPIStore(args.volume_root)
            panel = acquire_panel(client, store, args.dataset_id, config)
            result = ingest_works(client, store, args.dataset_id, config, max_pages=args.max_pages)
            print(json.dumps({"panel_rows": len(panel["records"]), **result}))
    finally:
        client.close()


if __name__ == "__main__":
    main()
