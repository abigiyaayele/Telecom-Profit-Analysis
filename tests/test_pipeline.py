import json

import pandas as pd
import pytest

from tellco.cli import main
from tellco.pipeline import run

BAD_ASSUMPTIONS = "break-even --price 1 --customers 0 --monthly-churn 0 --discount-rate 0"


def test_run_writes_a_complete_report(output):
    summary = json.loads((output / "summary.json").read_text())
    assert summary["synthetic"]
    assert not summary["app_volumes_usable"]
    findings = (output / "findings.md").read_text()
    assert findings.count("made-up demo data") == 1
    assert "nan" not in findings.lower()
    linked = {part.split(")")[0] for part in findings.split("](")[1:]}
    assert len(linked) == 5
    assert all((output / name).exists() for name in linked)


def test_only_totals_are_shared(output, sessions):
    codes = set(sessions["customer"])
    for path in [
        *(output / "tables").glob("*.csv"),
        output / "findings.md",
        output / "summary.json",
    ]:
        text = path.read_text()
        assert not any(code in text for code in codes), path.name
    stored = pd.read_sql("customer_scores", f"sqlite:///{output / 'customers' / 'scores.db'}")
    assert set(stored["customer"]) == codes


def test_same_input_gives_the_same_results(output, raw, config, tmp_path):
    (tmp_path / "tables").mkdir()
    (tmp_path / "tables" / "old.csv").touch()
    run(raw, tmp_path, config, salt="another secret")
    assert not (tmp_path / "tables" / "old.csv").exists()
    for name in ("findings.md", "summary.json"):
        assert (tmp_path / name).read_text() == (output / name).read_text()


def test_real_data_is_not_labelled_as_made_up(source, config, tmp_path):
    path = tmp_path / "sessions.csv"
    # Few customers return here, so this also covers a run without the repeat-use model
    real = source.drop(columns="Synthetic").drop_duplicates("MSISDN/Number")
    real.to_csv(path, index=False)
    settings = tmp_path / "config.yaml"
    settings.write_text("max_clusters: 3\nstability_runs: 1\nmin_customers_per_handset: 9999\n")
    out = tmp_path / "out"
    assert main(["run", str(path), "--output", str(out), "--config", str(settings)]) == 0
    assert pd.read_csv(out / "tables" / "handset_network.csv").empty
    findings = (out / "findings.md").read_text()
    assert "made-up" not in findings
    assert "Not analysed: Too few customers" in findings
    assert "too few customers per phone model" in findings
    assert json.loads((out / "summary.json").read_text())["synthetic"] is False


def test_demo_then_predict(tmp_path, capsys):
    out = tmp_path / "demo"
    assert main(["demo", "--customers", "400", "--output", str(out)]) == 0
    people = tmp_path / "people.csv"
    people.write_text(
        "sessions,hours,days_since_last,is_router,rtt_dl,speed_dl,resent_dl\n5,80,1,1,30,900,\n1,2,12,0,,40,\n"
    )
    capsys.readouterr()
    assert main(["predict", str(out / "customers" / "repeat_use.joblib"), str(people)]) == 0
    lines = capsys.readouterr().out.strip().splitlines()
    assert len(lines) == 3
    assert all(0 < float(line.rsplit(",", 1)[1]) < 1 for line in lines[1:])


def test_break_even_command(capsys):
    arguments = "--price 2400 --customers 10 --monthly-churn 0 --discount-rate 0 --years 1"
    assert main(["break-even", *arguments.split(), "--monthly-margin", "1"]) == 0
    printed = capsys.readouterr().out
    assert "20.00 a month" in printed
    assert "worth 120" in printed


@pytest.mark.parametrize(
    ("arguments", "message"),
    [
        (["run", "nowhere.csv"], "does not exist"),
        (["run", "--database"], "DATABASE_URL"),
        (
            BAD_ASSUMPTIONS.split(),
            "above zero",
        ),
    ],
)
def test_mistakes_give_a_clear_message(arguments, message, capsys, monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    assert main(arguments) == 1
    assert message in capsys.readouterr().err
