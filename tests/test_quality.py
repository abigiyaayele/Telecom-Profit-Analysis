import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from tellco.config import Config, load_config
from tellco.load import standardise
from tellco.quality import app_spread, check_quality, uniform_distance
from tellco.schema import APPS, SOURCE_COLUMNS
from tellco.synthetic import make_sessions

ROOT = Path(__file__).parents[1]
STATISTICS = ROOT / "reports" / "original_run_statistics.json"
REAL_RESULTS = ROOT / "reports" / "tellco"


def _problems(report) -> dict[str, bool]:
    return {check.name: check.problem for check in report.checks}


def test_finds_the_faults_of_the_real_file(raw):
    report = check_quality(raw, Config(max_uniform_distance=0.05))
    problems = _problems(report)
    for name in ("Empty rows", "Duration unit", "Traffic totals", "Customer numbers"):
        assert problems[name], name
    assert not report.app_volumes_usable
    assert len(report.generated_columns) == 14
    findings = {check.name: check.finding for check in report.checks}
    assert 'without "Other" in 100.0%; Upload' in findings["Traffic totals"]
    assert '"Dur. (ms)" is in seconds' in findings["Duration unit"]


def test_clean_data_raises_no_alarm():
    raw = standardise(make_sessions(500, generated_apps=False)).iloc[:-4]
    apps_dl = [f"{app}_dl" for app in APPS]
    raw = raw.assign(
        total_dl=raw[apps_dl].sum(axis=1),
        dur_ms_column=raw["dur_ms_1_column"],
        phone=33_600_000_001.0,
        rtt_dl=40.0,
        resent_dl=100.0,
    )
    report = check_quality(raw, Config())
    assert not any(_problems(report).values()), _problems(report)
    assert report.app_volumes_usable


def test_uniform_distance_separates_random_from_real_usage():
    rng = np.random.default_rng(0)
    assert uniform_distance(pd.Series(rng.uniform(0, 5e6, 20_000))) < 0.02
    assert uniform_distance(pd.Series(rng.lognormal(10, 1, 20_000))) > 0.5
    assert uniform_distance(pd.Series([np.nan, 0.0])) == 1


def test_even_spread_gives_even_quartiles(raw):
    table = app_spread(raw).set_index("column")
    assert len(table) == 14
    assert (table - [0.25, 0.5, 0.75]).abs().max(axis=None) < 0.06


def test_period_check_finds_a_file_cut_by_end_date(raw):
    late = raw[raw["end"].str.slice(0, 5) >= "04/24"]
    cut = {check.name: check for check in check_quality(late, Config()).checks}["Period covered"]
    # Sessions in the made-up data last a day or two, so one long session is added
    long = late.head(1).assign(start="04/02/2019 10:00")
    report = check_quality(pd.concat([late, long]), Config())
    found = {check.name: check for check in report.checks}["Period covered"]
    assert found.problem
    assert "02 April" in found.finding
    assert cut.finding != found.finding


def test_published_results_come_from_the_file_used_in_2024():
    """The saved statistics and the new results must describe the same data."""
    saved = json.loads(STATISTICS.read_text())
    summary = json.loads((REAL_RESULTS / "summary.json").read_text())
    assert summary["synthetic"] is False
    assert summary["sessions"] + sum(summary["dropped"].values()) == saved["sessions"] + 1
    table = pd.read_csv(REAL_RESULTS / "tables" / "app_spread.csv").set_index("column")
    for name, values in saved["app_volumes"].items():
        for quartile in ("q25", "q50", "q75"):
            expected = values[quartile] / values["max"]
            assert table.loc[SOURCE_COLUMNS[name], quartile] == pytest.approx(expected, abs=1e-4)


def test_original_run_download_total_leaves_out_other():
    for session in json.loads(STATISTICS.read_text())["example_sessions"]:
        assert session["gaming_dl"] + session["other_dl"] > session["total_dl"]


def test_original_run_duration_column_is_in_seconds():
    for session in json.loads(STATISTICS.read_text())["example_sessions"]:
        length = pd.Timestamp(session["end"]) - pd.Timestamp(session["start"])
        assert session["dur_ms_column"] == pytest.approx(length.total_seconds(), abs=60)


def test_default_settings_file_matches_the_code():
    path = Path(__file__).parents[1] / "configs" / "default.yaml"
    assert load_config(path) == Config()


def test_bad_settings_are_rejected(tmp_path):
    path = tmp_path / "config.yaml"
    path.write_text("top: 3")
    with pytest.raises(ValueError, match="top"):
        load_config(path)
    with pytest.raises(ValueError, match="min_clusters"):
        Config(min_clusters=1)
    with pytest.raises(ValueError, match="split_quantile"):
        Config(split_quantile=1)
