import json
import shutil
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).parents[1] / "app" / "dashboard.py")


@pytest.fixture
def app(output, monkeypatch):
    monkeypatch.setenv("TELLCO_RESULTS", str(output))
    return AppTest.from_file(APP, default_timeout=30).run()


def test_shows_results_and_labels_made_up_data(app):
    assert not app.exception
    assert "made-up demo data" in app.warning[0].value
    assert app.metric[0].label == "Customers"


def test_price_calculator_follows_the_inputs(app):
    needed = {m.label: m.value for m in app.metric}["Monthly margin needed per customer"]
    app.number_input[0].set_value(20_000_000.0).run()
    doubled = {m.label: m.value for m in app.metric}["Monthly margin needed per customer"]

    def number(text):
        return float(text.replace(",", ""))

    assert number(doubled) == pytest.approx(2 * number(needed), rel=0.001)


def test_works_without_a_repeat_use_model(output, monkeypatch, tmp_path):
    folder = tmp_path / "results"
    shutil.copytree(output, folder)
    summary = json.loads((folder / "summary.json").read_text())
    (folder / "summary.json").write_text(json.dumps(summary | {"repeat_use": None}))
    monkeypatch.setenv("TELLCO_RESULTS", str(folder))
    app = AppTest.from_file(APP, default_timeout=30).run()
    assert not app.exception
    assert "too few returning" in app.info[0].value


def test_explains_what_to_do_without_results(monkeypatch, tmp_path):
    monkeypatch.setenv("TELLCO_RESULTS", str(tmp_path))
    app = AppTest.from_file(APP, default_timeout=30).run()
    assert not app.exception
    assert "make demo" in app.info[0].value
