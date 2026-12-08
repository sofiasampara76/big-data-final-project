from pathlib import Path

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
