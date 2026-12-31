"""Check the one real result that survives: statistics saved in the 2024 notebooks.

The TellCo file is not available, but the notebooks printed summary statistics for all 150,000
sessions. They are enough to show that the app volumes are spread evenly, like random numbers.
"""

import argparse
import json
import math
from pathlib import Path
from typing import Any

import pandas as pd

from tellco import figures

# For an even spread from zero to the maximum, as shares of that maximum
EVEN_SPREAD = {"q25": 0.25, "q50": 0.5, "q75": 0.75, "mean": 0.5, "std": 1 / math.sqrt(12)}


def spread(statistics: dict[str, Any]) -> pd.DataFrame:
    """Each app column's quartiles, mean and standard deviation as a share of its maximum."""
    rows = {
        name.removesuffix(" (Bytes)"): {key: values[key] / values["max"] for key in EVEN_SPREAD}
        for name, values in statistics["app_volumes"].items()
    }
    return pd.DataFrame.from_dict(rows, orient="index")


def largest_gap(table: pd.DataFrame) -> float:
    return float((table - pd.Series(EVEN_SPREAD)).abs().max().max())


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--statistics", type=Path, default=Path("reports/original_run_statistics.json")
    )
    parser.add_argument(
        "--figure", type=Path, default=Path("reports/figures/original_app_spread.png")
    )
    args = parser.parse_args()
    table = spread(json.loads(args.statistics.read_text()))
    args.figure.parent.mkdir(parents=True, exist_ok=True)
    figures.original_spread(table, args.figure)
    print(table.map("{:.1%}".format).to_string())
    print(f"Largest gap from an even spread: {largest_gap(table):.2%} of the maximum")


if __name__ == "__main__":
    main()
