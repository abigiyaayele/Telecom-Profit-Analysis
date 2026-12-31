"""Checks on the raw data. Each one says what it found and what the analysis does about it."""

from collections.abc import Callable
from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy import stats

from tellco.clean import is_mobile_number, parse_time
from tellco.config import Config
from tellco.schema import APP_DL, APP_UL

COUNTER_LIMIT = 2**32  # largest value a 32-bit byte counter can hold


@dataclass(frozen=True)
class Check:
    name: str
    problem: bool
    finding: str
    action: str


@dataclass(frozen=True)
class QualityReport:
    checks: list[Check]
    uniform_distance: dict[str, float]
    app_spread: pd.DataFrame
    generated_columns: list[str]

    @property
    def app_volumes_usable(self) -> bool:
        return not self.generated_columns


def uniform_distance(values: pd.Series) -> float:
    """Distance from a perfectly even spread between zero and the maximum (0 is a match)."""
    values = values.dropna()
    if values.empty or values.max() <= 0:
        return 1.0
    return float(stats.kstest(values, stats.uniform(0, values.max()).cdf).statistic)


def app_spread(raw: pd.DataFrame) -> pd.DataFrame:
    """Quartiles of each app column as a share of its maximum; random numbers give 25, 50, 75%."""
    volumes = raw[[*APP_DL, *APP_UL]]
    quartiles = volumes.quantile([0.25, 0.5, 0.75]).T / volumes.max().to_numpy()[:, None]
    quartiles.columns = ["q25", "q50", "q75"]
    return quartiles.rename_axis("column").reset_index()


def _share(mask: pd.Series) -> float:
    return float(mask.mean()) if len(mask) else 0.0


def _duration_unit(raw: pd.DataFrame, column: str) -> str:
    """Compare a duration column with the time between start and end."""
    start = parse_time(raw["start"], raw["start_ms"])
    end = parse_time(raw["end"], raw["end_ms"])
    seconds = (end - start).dt.total_seconds()
    usable = (seconds > 0) & (raw[column] > 0)
    if not usable.any():
        return "unknown"
    ratio = float((raw.loc[usable, column] / seconds[usable]).median())
    for unit, expected in (("seconds", 1), ("milliseconds", 1e3), ("microseconds", 1e6)):
        if np.isclose(ratio, expected, rtol=0.05):
            return unit
    return "unknown"


def _total_matches(raw: pd.DataFrame, total: str, parts: list[str]) -> float:
    """Share of sessions whose total equals the sum of `parts`, allowing for rounding."""
    present = raw.dropna(subset=[total, *parts])
    return _share((present[parts].sum(axis=1) - present[total]).abs() <= 1)


def _check_empty(raw: pd.DataFrame) -> Check:
    empty = int(raw[["start", "end"]].isna().all(axis=1).sum())
    return Check("Empty rows", empty > 0, f"{empty:,} with no start or end time", "Dropped")


def _check_duration(raw: pd.DataFrame) -> Check:
    unit = _duration_unit(raw, "dur_ms_column")
    return Check(
        "Duration unit",
        unit != "milliseconds",
        f'"Dur. (ms)" is in {unit}; "Dur. (ms).1" is in {_duration_unit(raw, "dur_ms_1_column")}',
        "Duration is calculated from the start and end times",
    )


def _check_period(raw: pd.DataFrame) -> Check:
    start = parse_time(raw["start"], raw["start_ms"])
    end = parse_time(raw["end"], raw["end_ms"])
    cut = bool(end.min() - start.min() > pd.Timedelta(days=1))
    return Check(
        "Period covered",
        cut,
        f"Sessions start from {start.min():%d %B} to {start.max():%d %B %Y}, but all of them end "
        f"between {end.min():%d %B} and {end.max():%d %B %Y}",
        "Earlier sessions are missing unless they were very long, so growth is not measured"
        if cut
        else "None needed",
    )


def _check_totals(raw: pd.DataFrame) -> Check:
    findings, problem = [], False
    for label, total, parts in (
        ("Download", "total_dl", APP_DL),
        ("Upload", "total_ul", APP_UL),
    ):
        everything = _total_matches(raw, total, parts)
        without_other = _total_matches(raw, total, [p for p in parts if not p.startswith("other")])
        problem |= everything < 0.99
        findings.append(
            f"{label} total equals the sum of all apps in {everything:.1%} of sessions, "
            f'and the sum without "Other" in {without_other:.1%}'
        )
    return Check("Traffic totals", problem, "; ".join(findings), "Totals are recalculated")


def _check_phone(raw: pd.DataFrame) -> Check:
    phone = raw["phone"].dropna()
    odd = int((~is_mobile_number(phone)).sum())
    missing = int(raw["phone"].isna().sum())
    return Check(
        "Customer numbers",
        odd + missing > 0,
        f"{missing:,} sessions have no phone number and {odd:,} have one that is not a "
        "personal mobile number",
        "Dropped, because they cannot be linked to a person's behaviour",
    )


def _check_missing_network(raw: pd.DataFrame) -> Check:
    rtt, resent = raw["rtt_dl"].isna().mean(), raw["resent_dl"].isna().mean()
    return Check(
        "Missing network measurements",
        bool(max(rtt, resent) > 0.05),
        f"Delay is missing in {rtt:.1%} of sessions and resent data in {resent:.1%}",
        "Left empty instead of filled with the average, which outliers distort",
    )


def _check_counter(raw: pd.DataFrame) -> Check:
    top = raw["resent_dl"].max()
    capped = bool(0.99 * COUNTER_LIMIT < top <= COUNTER_LIMIT)
    return Check(
        "Counter limit",
        capped,
        f"Largest resent volume is {top:,.0f} bytes; a 32-bit counter stops at {COUNTER_LIMIT:,}",
        "Ranks and medians are used, which very large values do not affect",
    )


def check_quality(raw: pd.DataFrame, config: Config) -> QualityReport:
    distance = {column: uniform_distance(raw[column]) for column in [*APP_DL, *APP_UL]}
    generated = [name for name, d in distance.items() if d <= config.max_uniform_distance]
    checks: list[Callable[[pd.DataFrame], Check]] = [
        _check_empty,
        _check_duration,
        _check_period,
        _check_totals,
        _check_phone,
        _check_missing_network,
        _check_counter,
    ]
    uniform = Check(
        "App volumes",
        bool(generated),
        f"{len(generated)} of {len(distance)} app columns are spread evenly from zero to their "
        "maximum, as random numbers are and real usage is not",
        "App volumes are described but not used to score or group customers"
        if generated
        else "Total traffic is used to score customers",
    )
    return QualityReport(
        [*(check(raw) for check in checks), uniform], distance, app_spread(raw), generated
    )
