import pandas as pd

from research_trends import story


def _panel():
    rows = []
    for year in range(2015, 2025):
        field = 100 * (year - 2014)
        rows += [{"topic_id": "T1", "topic_name": "Big", "year": year, "n": 50 + year - 2015, "field_n": field},
                 {"topic_id": "T2", "topic_name": "Rising", "year": year, "n": 5 * (year - 2014), "field_n": field}]
    return pd.DataFrame(rows)


def test_share_paradox_picks_topic_growing_in_count_but_losing_share():
    row = story.share_paradox(_panel())
    assert row.topic_id == "T1"
    assert row.count_change > 0 > row.share_change
    assert story.field_totals(_panel()).iloc[-1] == 1000


def test_gainers_flags_large_topics_and_backtest_orders_methods():
    signals = pd.DataFrame({"topic_id": list("ABCD"), "topic_name": list("ABCD"), "cutoff": 2023, "eligible": True,
                            "recent_count": [10, 1000, 20, 500], "relative_growth": [0.9, 0.1, 0.5, -0.2]})
    top = story.gainers(signals, k=2)
    assert top.topic_id.tolist() == ["A", "C"] and not top.among_largest.any()
    evaluation = pd.DataFrame({"cutoff": [2020, 2021, 2020, 2021], "threshold": 100,
                               "method": ["growth", "growth", "volume", "volume"],
                               "spearman": [0.8, 0.6, 0.3, 0.1], "top_k_overlap": 0.5, "random_expected_overlap": 0.1})
    result = story.backtest(evaluation)
    assert result.method.tolist() == ["growth", "volume"]
    assert abs(result.spearman.iloc[0] - 0.7) < 1e-9
    assert result.attrs["cutoffs"] == [2020, 2021]


LABELS = {"growth": "Publication growth", "relative_growth": "Relative growth", "acceleration": "Acceleration",
          "composite": "Composite score", "volume": "Current publication volume"}


def _scores(**rho):
    frame = pd.DataFrame({"method": list(rho), "spearman": list(rho.values()), "top_k_overlap": 0.0})
    frame.attrs["cutoffs"] = [2020, 2021]
    return frame


def test_strength_wording_follows_thresholds():
    assert story.strength(0.05) == "no clear relation"
    assert story.strength(-0.3) == "a weak relation in the opposite direction"
    assert story.strength(0.8) == "a strong relation"


def test_backtest_wording_flips_when_size_wins():
    winning = story.backtest_step(_scores(growth=0.8, relative_growth=0.8, volume=0.4, acceleration=0.0), LABELS)
    assert "higher mean historical association than topic size" in winning["title"]
    assert "higher mean association than" in winning["body"] and "exactly the same order" in winning["body"]
    losing = story.backtest_step(_scores(growth=0.2, relative_growth=0.25, volume=0.6, acceleration=0.3), LABELS)
    assert "Topic size has a higher mean" in losing["title"]
    assert "lower mean association than" in losing["body"] and "exactly the same order" not in losing["body"]
    assert "Acceleration** shows a weak relation" in losing["body"]


def test_network_wording_flips_when_bridging_helps():
    base = {"communities": 5, "communities_with_top": 1, "median_top": 0.6, "median_other": 0.3, "spearman": 0.5, "k": 10}
    helps = story.network_step({**base, "partial": 0.3, "partials": [0.2, 0.3, 0.4, 0.3]})
    assert "positive additional association" in helps["title"] and "all come from one" in helps["body"]
    assert "bridge more than" in helps["body"]
    nothing = story.network_step({**base, "partial": 0.02, "median_top": 0.31, "communities_with_top": 4})
    assert "small additional association" in nothing["title"] and "bridge about as much as" in nothing["body"]


def test_field_and_gainers_wording_flip():
    flat = _panel().assign(field_n=1000)
    assert "similar story" in story.field_step(flat)["title"]
    assert "raw counts mislead" in story.field_step(_panel())["title"]
    top = pd.DataFrame({"topic_name": list("ABCD"), "among_largest": [True, True, True, False]})
    assert "mostly also the biggest" in story.gainers_step(top)["title"]
    assert "mostly not" in story.gainers_step(top.assign(among_largest=False))["title"]


def test_communities_shift_and_bridges():
    nodes = pd.DataFrame({"community": [1, 1, 2, 2, 3], "participation": [0.1, 0.6, 0.0, 0.2, None],
                          "degree": [2, 3, 1, 2, 0], "topic_name": list("ABCDE")}, index=["T1", "T2", "T3", "T4", "T5"])
    rows = []
    for year in range(2015, 2021):
        grow = year - 2014
        rows += [{"topic_id": t, "topic_name": n, "year": year, "n": v, "field_n": 100}
                 for t, n, v in [("T1", "A", 30), ("T2", "B", 10 + grow * 3), ("T3", "C", 40 - grow * 3),
                                 ("T4", "D", 10), ("T5", "E", 1)]]
    panel = pd.DataFrame(rows)
    labels = story.community_labels(nodes, panel)
    assert labels["T1"] == "C1 · A (+1)" and labels["T5"] == story.UNLINKED
    shares = story.community_shares(panel, labels)
    shift = story.shift_step(shares)
    assert shift["title"] == "Attention is moving between communities" and "**gained**: *C1 · A* (+" in shift["body"] and "**lost**: *C2 · C*" in shift["body"]
    stable = story.shift_step(shares.assign(share=50.0))
    assert stable["title"] == "The balance between communities is stable"
    assert "2 communities" in story.map_step(labels, "Linked.")["title"]
    pairs = pd.DataFrame({"source": ["T2", "T2", "T1"], "target": ["T1", "T3", "T4"], "works": [3, 1, 2]})
    table = story.bridges(pairs, labels, nodes, k=1)
    assert table.Topic.tolist() == ["B"] and table["Links go to"].iloc[0] == "C1 75% · C2 25%"


def test_stability_wording():
    assert story.stability_step(0.9, pd.Series([1.0, 0.9]))["level"] == "stable"
    shaky = story.stability_step(0.4, pd.Series([0.5, 0.9, 0.2]))
    assert shaky["level"] == "unstable" and "not reproducible" in shaky["text"] and "2 topics" in shaky["text"]


def test_community_named_after_hub_not_largest_topic():
    nodes = pd.DataFrame({"community": [1, 1, 1]}, index=["T1", "T2", "T3"])
    panel = pd.DataFrame({"topic_id": ["T1", "T2", "T3"], "topic_name": ["Big", "Hub", "Small"], "year": 2020,
                          "n": [100, 10, 5], "field_n": 200})
    pairs = pd.DataFrame({"source": ["T2", "T2"], "target": ["T1", "T3"], "works": [3, 3]})
    assert story.community_labels(nodes, panel, pairs)["T1"] == "C1 · Hub (+2)"
    assert story.community_labels(nodes, panel)["T1"] == "C1 · Big (+2)"


def test_effects_need_the_same_sign_in_every_cutoff():
    base = {"communities": 5, "communities_with_top": 4, "median_top": 0.3, "median_other": 0.3, "spearman": 0.0, "k": 10}
    noisy = story.network_step({**base, "partial": -0.17, "partials": [0.01, -0.18, -0.31, -0.18]})
    assert "No consistent additional association" in noisy["title"] and "varies across" in noisy["conclusion"]
    assert story.verdict(0.3, [0.2, 0.4, 0.3]) == "better"
    assert story.verdict(0.3, [0.2, -0.1, 0.8]) == "mixed"
    assert story.verdict(0.05, [0.1, 0.0]) == "same"
    scores = _scores(growth=0.6, relative_growth=0.6, volume=0.4, acceleration=0.0)
    scores.attrs["per_cutoff"] = pd.DataFrame({"growth": [0.9, 0.3, 0.6], "relative_growth": [0.9, 0.3, 0.6], "volume": [0.2, 0.5, 0.5]})
    assert "help in some years" in story.backtest_step(scores, LABELS)["title"]


def test_thirds_show_growth_staircase_and_flat_metric():
    rows = []
    for cutoff in (2020, 2021, 2022):
        for i in range(9):
            rows.append({"cutoff": cutoff, "layer": "co_assignment", "topic_id": f"T{i}", "growth": i,
                         "outcome": (i - 4) / 10,
                         "participation": [0.5, 0.1, 0.9, 0.9, 0.5, 0.1, 0.1, 0.9, 0.5][i]})
    history = pd.DataFrame(rows)
    table = story.thirds(history, "participation", "Community bridging")
    growth = table[table.by == "Publication growth"].set_index("third").change
    assert growth["Top third"] > growth["Middle third"] > growth["Bottom third"]
    text = story.thirds_step(table)
    assert "barely separates" in text
    strong = story.thirds(history.assign(participation=history.growth), "participation", "Community bridging")
    assert "about as well as growth" in story.thirds_step(strong)
