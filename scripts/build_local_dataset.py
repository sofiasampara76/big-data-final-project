"""Build a real OpenAlex dataset on this computer for the explorer (no Databricks needed).

    uv run python scripts/build_local_dataset.py --per-year 2000
    $env:RESEARCH_LOCAL_DIR = 'data/local/local-openalex'; uv run streamlit run app.py
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from research_trends.config import ProjectConfig
from research_trends.local import build


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--config", default="config/config.yaml")
    parser.add_argument("--root", default="data/local")
    parser.add_argument("--dataset", default="local-openalex")
    parser.add_argument("--per-year", type=int, default=2000, help="Random works per publication year (max 10000)")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    manifest = build(args.root, ProjectConfig.load(args.config), dataset=args.dataset, per_year=args.per_year,
                     seed=args.seed, api_key=os.environ.get("OPENALEX_API_KEY") or None)
    print(json.dumps({k: manifest[k] for k in ("dataset_id", "panel_topics", "panel_works", "metadata_records")}))


if __name__ == "__main__":
    main()
