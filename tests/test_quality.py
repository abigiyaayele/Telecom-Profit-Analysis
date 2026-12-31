import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from tellco.config import Config, load_config
from tellco.load import standardise
from tellco.original_run import largest_gap, spread
from tellco.quality import check_quality, uniform_distance
from tellco.synthetic import make_sessions

STATISTICS = Path(__file__).parents[1] / "reports" / "original_run_statistics.json"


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
    apps_dl = [
        c
        for c in raw
        if c.endswith("_dl")
        and c.split("_")[0]
        in {"social", "google", "email", "youtube", "netflix", "gaming", "other"}
    ]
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


def test_original_run_shows_generated_app_volumes():
    """This is a result about the real file, from statistics saved in the 2024 notebooks."""
    statistics = json.loads(STATISTICS.read_text())
    table = spread(statistics)
    assert len(table) == 7
    assert largest_gap(table) < 0.003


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
