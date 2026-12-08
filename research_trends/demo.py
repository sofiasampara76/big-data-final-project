"""Deterministic synthetic data for tests and UI preview; never research evidence."""
from __future__ import annotations

from dataclasses import replace

import numpy as np
import pandas as pd

from research_trends.analysis import all_indicators, analytic_fingerprint, evaluate
from research_trends.config import ProjectConfig
from research_trends.network import network_outputs


def demo_data():
    config = replace(ProjectConfig(), case_topics=("T90001", "T90002", "T90003", "T90004"))
    rows, topics = [], []
    names = ["Steady field growth", "Accelerating topic", "Declining topic", "Tiny fast-growing topic",
             "Early expansion", "Late expansion", "Stable volume", "Volatile topic",
             "Sustained growth", "Plateau", "Slow increase", "Small stable topic"]
    for i, name in enumerate(names):
        topic = f"T{90001 + i}"
        topics.append({"topic_id": topic, "topic_name": name, "description": "Synthetic example for interface verification.",
                       "subfield_id": "1702", "subfield_name": "Synthetic demonstration", "is_case_study": i < 4})
        for j, year in enumerate(config.years):
            formulas = [180 * 1.12 ** j, 30 + 9 * j ** 2, 400 * .86 ** j,
                        max(0, j - 5) ** 2, 80 + 280 / (1 + np.exp(-(j - 3))),
                        40 + 350 / (1 + np.exp(-(j - 8))), 150, 160 + 80 * np.sin(j * 1.7),
                        35 * 1.30 ** j, 30 + 500 * (1 - np.exp(-j / 2)), 130 + 8 * j, 4]
            rows.append({"topic_id": topic, "topic_name": name, "year": year,
                         "subfield_id": "1702", "n": max(0, int(formulas[i]))})
    panel = pd.DataFrame(rows)
    panel["field_n"] = panel.groupby("year").n.transform("sum")
    frames = {"gold_topic_year": panel, "gold_indicators": all_indicators(panel, config),
              "gold_evaluation": evaluate(panel, config), "dim_topics": pd.DataFrame(topics),
              "gold_reconciliation": pd.DataFrame(columns=["topic_id", "year", "n", "count", "difference"])}
    frames.update(network_outputs(*_demo_pairs(topics, config), panel, config))
    manifest = {"dataset_id": "synthetic-preview", "synthetic": True, "panel_topics": len(topics),
                "panel_works": int(panel.n.sum()), "source_completed_at": "Synthetic; not acquired from OpenAlex",
                "fingerprint": analytic_fingerprint(frames), "config": {"min_recent_count": 100},
                "validation": {"passed": True, "checks": {"synthetic_preview": True}, "quality": {"retained": 0}}}
    return frames, manifest


def _demo_pairs(topics, config):
    """Synthetic topic links: three groups of four topics, a few bridges, and outside topics."""
    rng = np.random.default_rng(7)
    ids = [t["topic_id"] for t in topics]
    outside = [f"T9{i:04d}" for i in range(9101, 9105)]
    names = pd.DataFrame([{"topic_id": t["topic_id"], "topic_name": t["topic_name"], "subfield_id": "1702",
                           "subfield_name": "Synthetic demonstration"} for t in topics] +
                         [{"topic_id": t, "topic_name": f"Outside example {i + 1}", "subfield_id": "9999",
                           "subfield_name": "Synthetic outside field"} for i, t in enumerate(outside)])
    rows = []
    for year_index, year in enumerate(config.years):
        for i, a in enumerate(ids):
            for j, b in enumerate(ids[i + 1:], start=i + 1):
                same_group = i // 4 == j // 4
                bridge = (i, j) in {(1, 4), (1, 8), (8, 5)}
                if same_group or bridge:
                    weight = int(rng.poisson(6 if same_group else 2 + year_index / 3))
                    rows += [("co_assignment", a, b, year, weight), ("citation", a, b, year, weight // 2),
                             ("citation", b, a, year, weight // 3)]
            rows.append(("co_assignment", a, outside[i % 4], year, int(rng.poisson(1 + 3 * (i in (1, 8))))))
    pairs = pd.DataFrame(rows, columns=["layer", "source", "target", "year", "works"])
    swap = pairs.layer.eq("co_assignment") & (pairs.source > pairs.target)
    pairs.loc[swap, ["source", "target"]] = pairs.loc[swap, ["target", "source"]].to_numpy()
    return pairs[pairs.works > 0].reset_index(drop=True), names
