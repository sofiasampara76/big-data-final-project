from dataclasses import replace

import numpy as np
import pandas as pd
import pytest

from research_trends import story
from research_trends.analysis import evaluate, indicators, primary_evaluation
from research_trends.config import ProjectConfig
from research_trends.network import community_stability, node_metrics, pair_counts, sampled_pair_counts


@pytest.fixture(scope="module")
def panel():
    rows = [{"topic_id": f"T{i}", "topic_name": f"Topic {i}", "year": year,
             "n": 100 + i * 20 + (year - 2015) ** (i % 3 + 1)}
            for i in range(8) for year in range(2015, 2026)]
    frame = pd.DataFrame(rows)
    frame["field_n"] = frame.groupby("year").n.transform("sum")
    return frame


def test_primary_ranking_and_composite_versions(panel):
    scores = indicators(panel, ProjectConfig(), 2025)
    expected = scores.sort_values(["relative_growth", "topic_id"], ascending=[False, True]).topic_id.tolist()
    assert scores.sort_values("rank").topic_id.tolist() == expected
    np.testing.assert_allclose(scores.growth_percentile, scores.relative_growth_percentile)
    np.testing.assert_allclose(scores.composite, (2 * scores.growth_percentile + scores.acceleration_percentile) / 3)
    np.testing.assert_allclose(scores.composite_candidate, (scores.relative_growth_percentile + scores.acceleration_percentile) / 2)
    assert scores.primary_method.eq("relative_growth").all()


def test_horizons_use_common_cutoffs_and_separate_primary_set(panel):
    result = evaluate(panel, replace(ProjectConfig(), top_k=2))
    primary = primary_evaluation(result)
    assert set(primary.horizon) == {2} and set(primary.cutoff) == {2020, 2021, 2022, 2023}
    sensitivity = result[result.evaluation_set == "horizon_sensitivity"]
    assert set(sensitivity.horizon) == {1, 2, 3}
    assert all(set(group.cutoff) == {2020, 2021, 2022} for _, group in sensitivity.groupby("horizon"))
    assert not result.holdout.any()
    assert result.random_overlap_lower.between(0, 1).all()
    assert result.random_overlap_upper.between(0, 1).all()
    assert (result.random_overlap_lower <= result.random_expected_overlap).all()
    assert (result.random_expected_overlap <= result.random_overlap_upper).all()
    # Adding diagnostic horizons must not change the headline means.
    polluted = result.copy()
    polluted.loc[polluted.evaluation_set != "primary", "spearman"] = -100
    pd.testing.assert_frame_equal(story.backtest(result), story.backtest(polluted))


def test_future_cited_endpoint_cannot_change_historical_network():
    works = pd.DataFrame([
        {"work_id": "W1", "year": 2020, "topic_id": "T1", "topic_ids": ["T1"], "referenced_works": ["W2", "W3"]},
        {"work_id": "W2", "year": 2022, "topic_id": "T2", "topic_ids": ["T2"], "referenced_works": []},
        {"work_id": "W3", "year": 2019, "topic_id": "T3", "topic_ids": ["T3"], "referenced_works": []},
    ])
    pairs = pair_counts(works)
    assert pairs.attrs["future_citations_excluded"] == 1
    assert set(zip(pairs.source, pairs.target, strict=True)) == {("T1", "T3")}
    complete = node_metrics(pairs, ["T1", "T2", "T3"], "citation", 2020)
    historical = node_metrics(pair_counts(works[works.year <= 2020]), ["T1", "T2", "T3"], "citation", 2020)
    pd.testing.assert_frame_equal(complete, historical)


def test_whole_work_resampling_keeps_triangle_edges_together():
    works = pd.DataFrame([{"work_id": f"W{i}", "year": 2020, "topic_id": "T1",
                           "topic_ids": ["T1", "T2", "T3"], "referenced_works": []} for i in range(40)])
    samples = sampled_pair_counts(works, samples=5)
    assert samples.groupby("sample_id").works.nunique().eq(1).all()
    assert samples.groupby("sample_id").size().eq(3).all()
    shuffled = sampled_pair_counts(works.sample(frac=1, random_state=2), samples=5)
    pd.testing.assert_frame_equal(samples, shuffled)
    pairs = pair_counts(works)
    nodes = node_metrics(pairs, ["T1", "T2", "T3"], "co_assignment").set_index("topic_id")
    stability = community_stability(pairs, nodes.index, "co_assignment", nodes.community, samples=5, sampled_pairs=samples)
    assert stability.ari.eq(1).all() and stability.stability.eq(1).all()
    unavailable = community_stability(pairs, nodes.index, "co_assignment", nodes.community)
    assert unavailable.ari.isna().all() and unavailable.stability.isna().all()


def test_empty_graph_and_undefined_partial_have_honest_messages():
    step = story.map_step(pd.Series([story.UNLINKED] * 3), "Citation links.")
    assert "No linked" in step["title"]
    base = {"communities": 3, "communities_with_top": 2, "median_top": .2,
            "median_other": .2, "spearman": np.nan, "partial": np.nan, "k": 10}
    message = story.network_step(base)
    assert "unavailable" in message["conclusion"]
    assert "adds nothing" not in message["body"]


def test_constant_network_metric_cannot_manufacture_thirds():
    history = pd.DataFrame({"cutoff": 2020, "layer": "co_assignment", "growth": range(9),
                            "outcome": np.linspace(-1, 1, 9), "participation": 0.0})
    result = story.thirds(history, "participation", "Community bridging")
    assert result.empty
    assert "Insufficient variation" in story.thirds_step(result)
    # A usable three-valued metric keeps each tied value in one group.
    result = story.thirds(history.assign(participation=np.repeat([.1, .5, .9], 3)), "participation", "Community bridging")
    assert len(result) == 6

