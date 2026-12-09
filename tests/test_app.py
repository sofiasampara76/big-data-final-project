from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest


def test_synthetic_preview_and_empty_selection(monkeypatch):
    monkeypatch.setenv("RESEARCH_DEMO", "1")
    app = AppTest.from_file(str(Path(__file__).parents[1] / "app.py"), default_timeout=40).run()
    assert not app.exception
    assert any("Synthetic preview" in message.value for message in app.warning)
    assert len(app.tabs) == 5
    assert any("raw counts mislead" in header.value for header in app.subheader)
    app.multiselect[0].set_value([]).run()
    assert not app.exception
    assert any("Select at least one topic" in message.value for message in app.info)


def test_app_without_configuration_does_not_fabricate_results(monkeypatch):
    monkeypatch.setenv("RESEARCH_DEMO", "0")
    monkeypatch.delenv("DATABRICKS_WAREHOUSE_ID", raising=False)
    app = AppTest.from_file(str(Path(__file__).parents[1] / "app.py"), default_timeout=30).run()
    assert not app.exception
    assert any("waiting for a published dataset" in message.value for message in app.info)


def test_network_tab_switches_layers(monkeypatch):
    monkeypatch.setenv("RESEARCH_DEMO", "1")
    app = AppTest.from_file(str(Path(__file__).parents[1] / "app.py"), default_timeout=40).run()
    layer = next(radio for radio in app.radio if radio.label.startswith("Link two topics"))
    layer.set_value("citation").run()
    assert not app.exception
    position = next(radio for radio in app.radio if radio.label == "Network measure to test")
    assert "external_share" not in position.options


def test_empty_citation_graph_does_not_crash_app(monkeypatch):
    from research_trends import demo
    from research_trends.config import ProjectConfig
    from research_trends.network import network_outputs

    frames, manifest = demo.demo_data()
    pairs = frames["gold_topic_pairs"]
    pairs = pairs[pairs.layer != "citation"]
    frames.update(network_outputs(pairs, frames["dim_topics"], frames["gold_topic_year"], ProjectConfig()))
    monkeypatch.setattr(demo, "demo_data", lambda: (frames, manifest))
    monkeypatch.setenv("RESEARCH_DEMO", "1")
    app = AppTest.from_file(str(Path(__file__).parents[1] / "app.py"), default_timeout=60).run()
    next(r for r in app.radio if r.label.startswith("Link two topics")).set_value("citation").run()
    assert not app.exception
    assert any("No links between topics" in message.value for message in app.info)


@pytest.mark.parametrize("nullable_columns", [False, True])
def test_older_release_uses_relative_growth_without_new_columns(monkeypatch, nullable_columns):
    from research_trends import demo
    from research_trends.analysis import primary_evaluation

    frames, manifest = demo.demo_data()
    frames["gold_indicators"] = frames["gold_indicators"].drop(columns=["composite_candidate", "primary_method", "scoring_version"])
    frames["gold_evaluation"] = primary_evaluation(frames["gold_evaluation"])
    frames["gold_evaluation"] = frames["gold_evaluation"][frames["gold_evaluation"].method != "composite_candidate"].drop(
        columns=["evaluation_set", "horizon", "random_overlap_lower", "random_overlap_upper"])
    if nullable_columns:
        # Delta schema evolution adds null columns to existing dataset partitions.
        frames["gold_evaluation"]["evaluation_set"] = None
        frames["gold_evaluation"]["horizon"] = None
        frames["gold_indicators"]["composite_candidate"] = None
    monkeypatch.setattr(demo, "demo_data", lambda: (frames, manifest))
    monkeypatch.setenv("RESEARCH_DEMO", "1")
    app = AppTest.from_file(str(Path(__file__).parents[1] / "app.py"), default_timeout=60).run()
    assert not app.exception
    method = next(s for s in app.selectbox if s.label == "Ranking indicator")
    assert method.value == "relative_growth"
    assert not any("Exploratory" in value for value in method.options)
