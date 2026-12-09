"""Deterministic synthetic data for tests and UI preview; never research evidence."""
from __future__ import annotations

from dataclasses import replace

import numpy as np
import pandas as pd

from research_trends.analysis import all_indicators, analytic_fingerprint, evaluate
from research_trends.config import ProjectConfig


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
    manifest = {"dataset_id": "synthetic-preview", "synthetic": True, "panel_topics": len(topics),
                "panel_works": int(panel.n.sum()), "source_completed_at": "Synthetic; not acquired from OpenAlex",
                "fingerprint": analytic_fingerprint(frames), "config": {"min_recent_count": 100},
                "validation": {"passed": True, "checks": {"synthetic_preview": True}, "quality": {"retained": 0}}}
    return frames, manifest
