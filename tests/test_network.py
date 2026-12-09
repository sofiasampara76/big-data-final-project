import gzip
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from research_trends.config import ProjectConfig
from research_trends.demo import demo_data
from research_trends.network import (
    community_stability,
    edges,
    network_evaluation,
    node_metrics,
    pair_counts,
    works_from_records,
)


def work(work_id, year, topics, refs=(), primary=None):
    return {"id": f"https://openalex.org/{work_id}", "publication_year": year,
            "primary_topic": {"id": f"https://openalex.org/{primary or topics[0]}"},
            "topics": [{"id": f"https://openalex.org/{t}", "display_name": t,
                        "subfield": {"id": "https://openalex.org/subfields/1702", "display_name": "AI"}} for t in topics],
            "referenced_works": [f"https://openalex.org/{r}" for r in refs]}


@pytest.fixture
def toy():
    records = [work("W1", 2018, ["T1", "T2", "T9"]), work("W2", 2020, ["T2", "T3"], refs=["W1", "W9"]),
               work("W3", 2022, ["T3", "T1"], refs=["W2", "W2", "W3"]), work("W1", 2018, ["T1"])]
    return works_from_records(records)


def test_records_are_normalized_and_deduplicated(toy):
    works, names = toy
    assert works.work_id.tolist() == ["W1", "W2", "W3"]
    assert works.loc[0, "topic_ids"] == ["T1", "T2", "T9"]
    assert works.loc[2, "referenced_works"] == ["W2", "W3"]
    assert set(names.topic_id) == {"T1", "T2", "T3", "T9"}


def test_pair_counts_cover_both_layers(toy):
    pairs = pair_counts(toy[0])
    co = pairs[pairs.layer == "co_assignment"]
    assert set(zip(co.source, co.target, co.year, strict=True)) == {
        ("T1", "T2", 2018), ("T1", "T9", 2018), ("T2", "T9", 2018), ("T2", "T3", 2020), ("T1", "T3", 2022)}
    assert (co.source < co.target).all()
    citation = pairs[pairs.layer == "citation"]
    # W2 (T2) cites W1 (T1); W3 (T3) cites W2 (T2) once despite the duplicate; self-citation and the
    # reference outside the corpus are dropped.
    assert set(zip(citation.source, citation.target, citation.works, strict=True)) == {("T2", "T1", 1), ("T3", "T2", 1)}


def test_networks_use_only_works_up_to_the_cutoff(toy):
    pairs = pair_counts(toy[0])
    assert len(edges(pairs, "co_assignment", 2019)) == 3
    assert len(edges(pairs, "co_assignment")) == 5
    later = pd.concat([pairs, pd.DataFrame([{"layer": "co_assignment", "source": "T1", "target": "T3",
                                             "year": 2024, "works": 500}])])
    pd.testing.assert_frame_equal(node_metrics(pairs, ["T1", "T2", "T3"], "co_assignment", 2021),
                                  node_metrics(later, ["T1", "T2", "T3"], "co_assignment", 2021))


def test_external_share_and_participation(toy):
    metrics = node_metrics(pair_counts(toy[0]), ["T1", "T2", "T3"], "co_assignment").set_index("topic_id")
    assert metrics.loc["T1", "external_share"] == pytest.approx(1 / 3)
    assert metrics.loc["T3", "external_share"] == 0
    assert metrics.participation.between(0, 1).all()
    citation = node_metrics(pair_counts(toy[0]), ["T1", "T2", "T3"], "citation")
    assert citation.external_share.isna().all()


def test_participation_identifies_bridges():
    rows = []
    for group in (["A1", "A2", "A3"], ["B1", "B2", "B3"]):
        for i, a in enumerate(group):
            for b in group[i + 1:]:
                rows.append(("co_assignment", a, b, 2020, 20))
    rows += [("co_assignment", "A1", "B1", 2020, 5)]
    pairs = pd.DataFrame(rows, columns=["layer", "source", "target", "year", "works"])
    metrics = node_metrics(pairs, ["A1", "A2", "A3", "B1", "B2", "B3"], "co_assignment").set_index("topic_id")
    assert metrics.loc["A1", "community"] != metrics.loc["B1", "community"]
    assert metrics.loc["A1", "participation"] > 0
    assert metrics.loc["A2", "participation"] == 0
    assert metrics.loc["A1", "betweenness"] > metrics.loc["A2", "betweenness"]


def test_network_evaluation_matches_indicator_outcomes():
    frames, _ = demo_data()
    result = network_evaluation(frames["gold_topic_pairs"], frames["gold_topic_year"], ProjectConfig())
    assert set(result.cutoff) == set(ProjectConfig().evaluation_cutoffs)
    assert not ((result.layer == "citation") & (result.metric == "external_share")).any()
    ok = result[result.status == "ok"]
    assert ok[["spearman_outcome", "spearman_growth", "partial_given_growth"]].abs().le(1 + 1e-9).all().all()
    assert np.isfinite(ok.spearman_outcome).all()


def test_development_sample_builds_a_network():
    path = Path(__file__).parents[1] / "data/sample/openalex_works_sample.jsonl.gz"
    with gzip.open(path, "rt", encoding="utf-8") as handle:
        works, names = works_from_records(json.loads(line) for line in handle)
    pairs = pair_counts(works)
    assert {"co_assignment", "citation"} <= set(pairs.layer)
    scope = names[names.subfield_id.isin(["1702", "1707"])].topic_id
    metrics = node_metrics(pairs, scope, "co_assignment")
    assert len(metrics) == len(scope) and metrics.community.min() == 1


def test_communities_are_stable_for_clear_groups_and_seed_free():
    groups = [[f"T9{g}{i}" for i in range(5)] for g in range(3)]
    rows = [{"layer": "co_assignment", "source": a, "target": b, "year": 2020, "works": 40}
            for group in groups for i, a in enumerate(group) for b in group[i + 1:]]
    rows += [{"layer": "co_assignment", "source": groups[0][0], "target": groups[1][0], "year": 2020, "works": 2}]
    pairs = pd.DataFrame(rows)
    scope = [t for group in groups for t in group]
    nodes = node_metrics(pairs, scope, "co_assignment").set_index("topic_id")
    assert nodes.community.nunique() == 3
    # Explicitly supplied resamples retain these unambiguous groups.
    resamples = pd.concat([pairs.assign(sample_id=i) for i in range(5)], ignore_index=True)
    stability = community_stability(pairs, scope, "co_assignment", nodes.community, samples=5, sampled_pairs=resamples)
    assert stability.ari.iloc[0] == pytest.approx(1.0)
    assert (stability.stability == 1.0).all()
