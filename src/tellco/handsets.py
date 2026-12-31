"""Does the network perform differently on different phones?"""

from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy import stats

from tellco.config import Config
from tellco.schema import PHONE


@dataclass(frozen=True)
class HandsetComparison:
    table: pd.DataFrame
    tests: pd.DataFrame


def _interval(
    values: pd.Series, rng: np.random.Generator, draws: int = 1000
) -> tuple[float, float]:
    sample = rng.choice(values.to_numpy(), size=(draws, len(values)))
    low, high = np.quantile(np.median(sample, axis=1), [0.025, 0.975])
    return float(low), float(high)


def compare_handsets(customers: pd.DataFrame, config: Config) -> HandsetComparison:
    """Median speed and delay on the most common phones, tested across handsets.

    With this many customers tiny differences are "significant", so the effect size (epsilon
    squared, the share of rank variation explained by the handset) is what matters.
    """
    customers = customers[customers["device"] == PHONE]
    counts = customers["handset"].value_counts()
    names = counts[counts >= config.min_customers_per_handset].head(config.top_n).index
    chosen = customers[customers["handset"].isin(names)]
    rng = np.random.default_rng(config.random_state)

    rows = []
    for name in names:
        group = chosen[chosen["handset"] == name]
        row: dict[str, object] = {"handset": name, "customers": len(group)}
        for metric in ("speed_dl", "rtt_dl"):
            values = group[metric].dropna()
            low, high = _interval(values, rng) if len(values) else (np.nan, np.nan)
            row |= {metric: values.median(), f"{metric}_low": low, f"{metric}_high": high}
        rows.append(row)

    tests = []
    for metric in ("speed_dl", "rtt_dl"):
        measured = chosen.dropna(subset=[metric])
        groups = [part.to_numpy() for _, part in measured.groupby("handset")[metric]]
        if len(groups) < 2 or measured[metric].nunique() < 2:
            continue
        h, p = stats.kruskal(*groups)
        tests.append({"metric": metric, "p_value": p, "effect_size": h / (len(measured) - 1)})
    # Naming the columns keeps the saved file readable when no model has enough customers
    names = ["handset", "customers"]
    names += [
        f"{metric}{end}" for metric in ("speed_dl", "rtt_dl") for end in ("", "_low", "_high")
    ]
    return HandsetComparison(
        pd.DataFrame(rows, columns=names),
        pd.DataFrame(tests, columns=["metric", "p_value", "effect_size"]),
    )
