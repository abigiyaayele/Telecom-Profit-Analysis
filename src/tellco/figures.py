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


def _app_name(column: str) -> str:
    app, way = column.rsplit("_", 1)
    return f"{app.replace('_', ' ').capitalize()}, {'download' if way == 'dl' else 'upload'}"


def makers(table: pd.DataFrame, path: Path, synthetic: bool) -> None:
    figure, ax = plt.subplots(figsize=(7, 0.4 * len(table) + 1.2))
    _bars(ax, table["maker"], table["share"], [f"{share:.1%}" for share in table["share"]])
    _save(figure, "Share of phone customers by maker", path, synthetic)


def segments(table: pd.DataFrame, path: Path, synthetic: bool) -> None:
    figure, ax = plt.subplots(figsize=(7, 0.5 * len(table) + 1.2))
    labels = [
        f"{n:,} ({share:.0%})" for n, share in zip(table["customers"], table["share"], strict=True)
    ]
    _bars(ax, table["segment"], table["customers"], labels)
    _save(figure, "Customers by activity and network delay", path, synthetic)


def handset_delay(table: pd.DataFrame, path: Path, synthetic: bool) -> None:
    """Dots with 95% ranges, because the axis does not need to start at zero."""
    table = table.dropna(subset=["rtt_dl"]).sort_values("rtt_dl")
    figure, ax = plt.subplots(figsize=(7, 0.4 * len(table) + 1.4))
    ax.hlines(table["handset"], table["rtt_dl_low"], table["rtt_dl_high"], color=GREY, lw=2)
    ax.plot(table["rtt_dl"], table["handset"], "o", color=BLUE, ms=8)
    ax.invert_yaxis()
    ax.grid(axis="x", color=GRID)
    ax.set_xlabel("Median delay in milliseconds, with 95% range (lower is better)")
    _save(figure, "Network delay on the most common phones", path, synthetic)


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


def app_spread(table: pd.DataFrame, path: Path, synthetic: bool) -> None:
    """Quartiles of the app volumes against those of evenly spread random numbers."""
    names = table["column"].map(_app_name)
    figure, ax = plt.subplots(figsize=(7, 0.3 * len(table) + 1.7))
    for x, label in ((0.25, "25%"), (0.5, "50%"), (0.75, "75%")):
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
        ax.plot(table[name], names, "o", color=BLUE, ms=7)
    ax.invert_yaxis()
    ax.set_xlim(0, 1)
    ax.xaxis.set_major_formatter(lambda value, _: f"{value:.0%}")
    ax.set_xlabel("Volume as a share of the column's maximum. Dashed lines: random numbers")
    _save(figure, "App volumes against random numbers", path, synthetic)
