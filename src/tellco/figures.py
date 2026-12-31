"""Charts for the report. Made-up data is labelled on the chart itself."""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.axes import Axes
from matplotlib.figure import Figure

BLUE, GREY = "#257de0", "#b8b8b8"
INK, MUTED, GRID = "#191919", "#666666", "#e6e6e6"

plt.rcParams.update(
    {
        "font.size": 10,
        "text.color": INK,
        "axes.edgecolor": GRID,
        "axes.labelcolor": MUTED,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "xtick.color": MUTED,
        "ytick.color": INK,
        "ytick.major.size": 0,
        "axes.axisbelow": True,
    }
)


def _save(figure: Figure, title: str, path: Path, synthetic: bool) -> None:
    label = f"MADE-UP DEMO DATA  |  {title}" if synthetic else title
    figure.suptitle(label, x=0.01, ha="left", fontsize=12, fontweight="bold")
    figure.tight_layout()
    figure.savefig(path, dpi=160, facecolor="white")
    plt.close(figure)


def _bars(ax: Axes, names: pd.Series, values: pd.Series, labels: list[str]) -> None:
    ax.barh(names, values, color=BLUE, height=0.6)
    ax.invert_yaxis()
    ax.set_xticks([])
    ax.spines["bottom"].set_visible(False)
    for y, (value, label) in enumerate(zip(values, labels, strict=True)):
        ax.annotate(label, (value, y), xytext=(5, 0), textcoords="offset points", va="center")
    ax.margins(x=0.15)


def makers(table: pd.DataFrame, path: Path, synthetic: bool) -> None:
    figure, ax = plt.subplots(figsize=(7, 0.4 * len(table) + 1.2))
    _bars(ax, table["maker"], table["share"], [f"{share:.1%}" for share in table["share"]])
    _save(figure, "Share of customers by handset maker", path, synthetic)


def segments(table: pd.DataFrame, path: Path, synthetic: bool) -> None:
    figure, ax = plt.subplots(figsize=(7, 0.5 * len(table) + 1.2))
    labels = [
        f"{n:,} ({share:.0%})" for n, share in zip(table["customers"], table["share"], strict=True)
    ]
    _bars(ax, table["segment"], table["customers"], labels)
    _save(figure, "Customers by engagement and network experience", path, synthetic)


def handset_delay(table: pd.DataFrame, path: Path, synthetic: bool) -> None:
    """Dots with 95% ranges, because the axis does not need to start at zero."""
    table = table.dropna(subset=["rtt_dl"]).sort_values("rtt_dl")
    figure, ax = plt.subplots(figsize=(7, 0.4 * len(table) + 1.4))
    ax.hlines(table["handset"], table["rtt_dl_low"], table["rtt_dl_high"], color=GREY, lw=2)
    ax.plot(table["rtt_dl"], table["handset"], "o", color=BLUE, ms=8)
    ax.invert_yaxis()
    ax.grid(axis="x", color=GRID)
    ax.set_xlabel("Median delay in milliseconds, with 95% range (lower is better)")
    _save(figure, "Network delay on the most common handsets", path, synthetic)


def model_scores(table: pd.DataFrame, path: Path, synthetic: bool) -> None:
    figure, ax = plt.subplots(figsize=(7, 2.6))
    ax.axvline(0.5, color=MUTED, lw=1, ls="--")
    ax.plot(table["auc"], table["model"], "o", color=BLUE, ms=8)
    for y, auc in enumerate(table["auc"]):
        ax.annotate(f"{auc:.3f}", (auc, y), xytext=(8, 0), textcoords="offset points", va="center")
    ax.invert_yaxis()
    ax.grid(axis="x", color=GRID)
    ax.margins(x=0.2, y=0.15)
    ax.set_xlabel("AUC on customers the model has not seen (0.5 is guessing)")
    _save(figure, "Can we tell who will come back?", path, synthetic)


def app_spread(distances: dict[str, float], limit: float, path: Path, synthetic: bool) -> None:
    table = pd.Series(distances).sort_values()
    figure, ax = plt.subplots(figsize=(7, 0.32 * len(table) + 1.4))
    ax.axvline(limit, color=MUTED, lw=1, ls="--")
    ax.annotate(
        "limit",
        (limit, 1),
        xycoords=("data", "axes fraction"),
        xytext=(4, -2),
        textcoords="offset points",
        color=MUTED,
        va="top",
    )
    ax.plot(table.to_numpy(), table.index.str.replace("_", " "), "o", color=BLUE, ms=7)
    ax.grid(axis="x", color=GRID)
    ax.set_xlim(left=0)
    ax.set_xlabel("Distance from a perfectly even random spread (0 is a match)")
    _save(figure, "Do the app volumes look like real usage?", path, synthetic)


def original_spread(table: pd.DataFrame, path: Path) -> None:
    """Quartiles from the real TellCo file against those of evenly spread random numbers."""
    figure, ax = plt.subplots(figsize=(7, 3.8))
    for x, label in ((0.25, "lowest 25%"), (0.5, "half"), (0.75, "lowest 75%")):
        ax.axvline(x, color=MUTED, lw=1, ls="--")
        ax.annotate(
            f"{label} of sessions",
            (x, 1),
            xycoords=("data", "axes fraction"),
            xytext=(0, 4),
            textcoords="offset points",
            ha="center",
            color=MUTED,
        )
    for name in ("q25", "q50", "q75"):
        ax.plot(table[name], table.index, "o", color=BLUE, ms=8)
    ax.invert_yaxis()
    ax.set_xlim(0, 1)
    ax.xaxis.set_major_formatter(lambda value, _: f"{value:.0%}")
    ax.set_xlabel("Volume as a share of the column's maximum. Dashed lines: random numbers")
    _save(figure, "TellCo app volumes match random numbers", path, synthetic=False)
