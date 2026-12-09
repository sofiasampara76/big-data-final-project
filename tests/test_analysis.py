from dataclasses import replace

import numpy as np
import pandas as pd
import pytest

from research_trends.analysis import analytic_fingerprint, evaluate, indicators, validate_panel
from research_trends.config import ProjectConfig
from research_trends.demo import demo_data


@pytest.fixture
def panel():
    return demo_data()[0]["gold_topic_year"].copy()


def test_future_records_cannot_change_historical_features(panel):
    config = ProjectConfig()
    baseline = indicators(panel, config, 2020)
    changed = panel.copy()
    changed.loc[changed.year > 2020, "n"] *= 30
    changed["field_n"] = changed.groupby("year").n.transform("sum")
    changed["cited_by_count"] = 99999999
    pd.testing.assert_frame_equal(baseline, indicators(changed, config, 2020))


def test_relative_growth_separates_field_expansion():
    rows = []
    config = ProjectConfig()
    for year in config.years:
        n = 100 * 2 ** (year - config.start_year)
        for topic in ("T1", "T2"):
            rows.append({"topic_id": topic, "topic_name": topic, "year": year, "n": n, "field_n": 2 * n})
    result = indicators(pd.DataFrame(rows), config, 2020)
    assert (result.growth > 0).all()
    # One-publication smoothing makes the otherwise exact zero slightly negative.
    assert np.allclose(result.relative_growth, 0, atol=.002)


def test_small_topic_visible_but_not_ranked(panel):
    result = indicators(panel, ProjectConfig(), 2020)
    small = result[result.topic_id == "T90004"].iloc[0]
    assert not small.eligible
    assert pd.isna(small.composite)
    assert "100" in small.reason


def test_missing_year_is_not_silently_zero_filled(panel):
    with pytest.raises(ValueError, match="missing years"):
        validate_panel(panel.drop(panel.index[0]), ProjectConfig())


@pytest.mark.parametrize("problem", ["duplicate", "denominator", "negative", "fractional"])
def test_panel_integrity(panel, problem):
    if problem == "duplicate":
        panel = pd.concat([panel, panel.iloc[:1]])
    elif problem == "denominator":
        panel.loc[0, "field_n"] += 1
    elif problem == "negative":
        panel.loc[0, "n"] = -1
    else:
        panel["n"] = panel.n.astype(float)
        panel.loc[0, "n"] += .5
    with pytest.raises(ValueError):
        validate_panel(panel, ProjectConfig())


def test_rank_ties_are_deterministic(panel):
    result = indicators(panel, ProjectConfig(), 2025)
    shuffled = indicators(panel.sample(frac=1, random_state=2), ProjectConfig(), 2025)
    pd.testing.assert_frame_equal(result, shuffled)


def test_early_cutoff_has_explanations(panel):
    result = indicators(panel, ProjectConfig(), 2017)
    assert not result.eligible.any()
    assert (result.reason == "Insufficient history").all()


def test_evaluation_sensitivity_and_holdout(panel):
    result = evaluate(panel, ProjectConfig())
    assert len(result[result.evaluation_set == "primary"]) == 4 * 3 * 6
    assert set(result.threshold) == {50, 100, 200}
    assert not result.holdout.any()
    primary = result[result.evaluation_set == "primary"]
    assert set(primary[primary.latest_cutoff].cutoff) == {2023}
    assert result.top_k_overlap.between(0, 1).all()


def test_fingerprint_is_order_independent(panel):
    assert analytic_fingerprint({"panel": panel}) == analytic_fingerprint({"panel": panel.sample(frac=1, random_state=4)})


def test_evaluation_uses_only_pre_cutoff_eligibility(panel):
    config = replace(ProjectConfig(), evaluation_cutoffs=(2020,))
    first = evaluate(panel, config)
    panel.loc[(panel.topic_id == "T90004") & (panel.year > 2020), "n"] = 100000
    panel["field_n"] = panel.groupby("year").n.transform("sum")
    second = evaluate(panel, config)
    pd.testing.assert_series_equal(first.eligible_topics, second.eligible_topics)
