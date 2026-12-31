"""Run every step in order and save the results."""

import json
import logging
import shutil
from pathlib import Path
from typing import Any

import pandas as pd

from tellco import figures, overview
from tellco.clean import clean
from tellco.clusters import cluster, profile
from tellco.config import Config
from tellco.customers import customer_table
from tellco.handsets import compare_handsets
from tellco.quality import check_quality
from tellco.repeat_use import analyse_repeat_use, save_model
from tellco.report import write_findings
from tellco.scores import engagement_features, score_customers, segment_table
from tellco.store import save_scores

log = logging.getLogger(__name__)


def run(
    raw: pd.DataFrame,
    output: Path,
    config: Config,
    salt: str | None = None,
    database_url: str | None = None,
) -> dict[str, Any]:
    """Analyse loaded sessions and write tables, charts, a model and a report to `output`.

    Files directly inside `output` hold totals only. Customer-level data goes to
    `output/customers`, which must not be shared.
    """
    synthetic = bool(raw.attrs.get("synthetic"))
    quality = check_quality(raw, config)
    for check in quality.checks:
        if check.problem:
            log.warning("%s: %s. %s.", check.name, check.finding, check.action)

    cleaned = clean(raw, salt)
    sessions = cleaned.sessions
    customers = customer_table(sessions)

    engagement = customers[engagement_features(quality.app_volumes_usable)]
    groups = cluster(engagement, config)
    scores = score_customers(customers, quality.app_volumes_usable)
    scores.insert(0, "engagement_group", groups.labels)
    handsets = compare_handsets(customers, config)
    try:
        repeat_use, repeat_use_error = analyse_repeat_use(sessions, config), None
    except ValueError as error:
        log.warning("Repeat use was not analysed: %s", error)
        repeat_use, repeat_use_error = None, str(error)

    tables = {
        "app_spread": quality.app_spread,
        "devices": overview.devices(customers),
        "makers": overview.top_makers(customers, config.top_n),
        "handsets": overview.top_handsets(customers, config.top_n),
        "handsets_by_maker": overview.top_handsets_by_maker(customers),
        "usage_deciles": overview.usage_deciles(customers),
        "apps": overview.app_traffic(sessions),
        "sessions_by_day": overview.sessions_by_day(sessions),
        "engagement_choices": groups.choices,
        "engagement_profile": profile(engagement, groups.labels),
        "segments": segment_table(customers, scores),
        "handset_network": handsets.table,
        "handset_tests": handsets.tests,
    }
    if repeat_use:
        tables |= {
            "repeat_use_scores": repeat_use.scores,
            "repeat_use_odds": repeat_use.odds,
            "repeat_use_by_device": repeat_use.by_device,
        }
        if repeat_use.slow_phones:
            tables["repeat_use_by_delay"] = repeat_use.slow_phones.table

    results: dict[str, Any] = {
        **tables,
        "quality": quality,
        "dropped": cleaned.dropped,
        "sessions": len(sessions),
        "customer_count": len(customers),
        "first_day": sessions["start"].min(),
        "last_day": sessions["end"].max(),
        "engagement_groups": groups,
        "repeat_use": repeat_use,
        "repeat_use_error": repeat_use_error,
    }

    # Start clean, so results of an earlier run are never mixed in
    for folder in ("tables", "figures", "customers"):
        shutil.rmtree(output / folder, ignore_errors=True)
        (output / folder).mkdir(parents=True)
    for name, table in tables.items():
        table.to_csv(output / "tables" / f"{name}.csv", index=False)
    _draw(results, output / "figures", synthetic)
    save_scores(scores, database_url or f"sqlite:///{output / 'customers' / 'scores.db'}")
    if repeat_use:
        save_model(repeat_use, output / "customers" / "repeat_use.joblib", synthetic)
    (output / "summary.json").write_text(json.dumps(_summary(results, synthetic), indent=2) + "\n")
    (output / "findings.md").write_text(write_findings(results, synthetic))
    log.info("Results are in %s", output)
    return results


def _draw(results: dict[str, Any], folder: Path, synthetic: bool) -> None:
    figures.app_spread(results["app_spread"], folder / "app_spread.png", synthetic)
    figures.makers(results["makers"], folder / "makers.png", synthetic)
    figures.segments(results["segments"], folder / "segments.png", synthetic)
    if len(results["handset_tests"]):
        figures.handset_delay(results["handset_network"], folder / "handset_delay.png", synthetic)
    if results["repeat_use"]:
        figures.model_scores(results["repeat_use_scores"], folder / "repeat_use.png", synthetic)


def _summary(results: dict[str, Any], synthetic: bool) -> dict[str, Any]:
    repeat_use = results["repeat_use"]
    slow = repeat_use.slow_phones if repeat_use else None
    return {
        "synthetic": synthetic,
        "sessions": results["sessions"],
        "customers": results["customer_count"],
        "first_day": str(results["first_day"].date()),
        "last_day": str(results["last_day"].date()),
        "dropped": results["dropped"],
        "app_volumes_usable": results["quality"].app_volumes_usable,
        "checks": [vars(check) for check in results["quality"].checks],
        "engagement_groups": results["engagement_groups"].k,
        "engagement_groups_stable": results["engagement_groups"].stable,
        "repeat_use": {
            "split": str(repeat_use.split),
            "customers": repeat_use.customers,
            "return_rate": repeat_use.return_rate,
            "network_gain": repeat_use.network_gain,
            "network_gain_low": repeat_use.network_gain_low,
            "network_gain_high": repeat_use.network_gain_high,
            "slow_phones": {
                "odds_ratio": slow.odds_ratio,
                "low": slow.low,
                "high": slow.high,
            }
            if slow
            else None,
        }
        if repeat_use
        else None,
    }
