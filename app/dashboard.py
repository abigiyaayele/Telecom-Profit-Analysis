"""Dashboard over the totals saved by `tellco run` or `tellco demo`. Reads no customer data."""

import json
import os
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from tellco.valuation import Assumptions, base_value, break_even_margin

BLUE, GREY = "#257de0", "#b8b8b8"

st.set_page_config(page_title="TellCo customer analysis", layout="wide")


def results_folder() -> Path | None:
    chosen = os.environ.get("TELLCO_RESULTS")
    options = [Path(chosen)] if chosen else [Path("outputs/tellco"), Path("outputs/demo")]
    return next((path for path in options if (path / "summary.json").exists()), None)


def bars(names: pd.Series, values: pd.Series, labels: list[str]) -> go.Figure:
    figure = go.Figure(
        go.Bar(
            x=values,
            y=names,
            orientation="h",
            marker_color=BLUE,
            text=labels,
            textposition="outside",
            cliponaxis=False,
            hovertemplate="%{y}: %{text}<extra></extra>",
        )
    )
    figure.update_yaxes(autorange="reversed")
    figure.update_xaxes(visible=False)
    figure.update_layout(height=60 + 42 * len(names), margin={"l": 0, "r": 90, "t": 10, "b": 10})
    return figure


st.title("TellCo customer analysis")
folder = results_folder()
if folder is None:
    st.info("No results yet. Run `make demo`, or `tellco run data/tellco.csv` with the real data.")
    st.stop()

summary = json.loads((folder / "summary.json").read_text())


def table(name: str) -> pd.DataFrame:
    return pd.read_csv(folder / "tables" / f"{name}.csv")


if summary["synthetic"]:
    st.warning("This is made-up demo data. It says nothing about TellCo.")

customers_tab, network_tab, price_tab, data_tab = st.tabs(
    ["Customers", "Network", "Purchase price", "Data checks"]
)

with customers_tab:
    left, right = st.columns(2)
    left.metric("Customers", f"{summary['customers']:,}")
    right.metric("Sessions", f"{summary['sessions']:,}")
    st.caption(f"Sessions from {summary['first_day']} to {summary['last_day']}")

    st.subheader("Engagement and network experience")
    segments = table("segments")
    labels = [
        f"{n:,} ({share:.0%})"
        for n, share in zip(segments["customers"], segments["share"], strict=True)
    ]
    st.plotly_chart(bars(segments["segment"], segments["customers"], labels), width="stretch")
    st.caption("Groups are split at the median scores, so they are relative to other customers.")
    with st.expander("Show as a table"):
        st.dataframe(segments, hide_index=True)

    st.subheader("Handset makers")
    makers = table("makers")
    st.plotly_chart(
        bars(makers["maker"], makers["share"], [f"{share:.1%}" for share in makers["share"]]),
        width="stretch",
    )
    maker = st.selectbox("Top handsets for", table("handsets_by_maker")["maker"].unique())
    handsets = table("handsets_by_maker").query("maker == @maker")
    st.dataframe(handsets.drop(columns="maker"), hide_index=True)

with network_tab:
    st.subheader("Do customers with a better network come back?")
    repeat_use = summary["repeat_use"]
    if repeat_use is None:
        st.info("There were too few returning customers to analyse this.")
    else:
        low, high = repeat_use["network_gain_low"], repeat_use["network_gain_high"]
        left, right = st.columns(2)
        left.metric("Customers who came back", f"{repeat_use['return_rate']:.1%}")
        right.metric("AUC gained from network data", f"{repeat_use['network_gain']:+.3f}")
        st.caption(
            f"95% range: {low:+.3f} to {high:+.3f}. A range that includes zero means no clear "
            "gain. This is an association, not proof of cause."
        )
        st.dataframe(table("repeat_use_scores"), hide_index=True)

    st.subheader("Delay on the most common handsets")
    network = table("handset_network")
    if network.empty:
        st.info("No handset has enough customers to compare.")
    else:
        network = network.sort_values("rtt_dl")
        dots = go.Figure(
            go.Scatter(
                x=network["rtt_dl"],
                y=network["handset"],
                mode="markers",
                marker={"color": BLUE, "size": 11},
                error_x={
                    "type": "data",
                    "symmetric": False,
                    "array": network["rtt_dl_high"] - network["rtt_dl"],
                    "arrayminus": network["rtt_dl"] - network["rtt_dl_low"],
                    "color": GREY,
                },
                hovertemplate="%{y}: %{x:.0f} ms<extra></extra>",
            )
        )
        dots.update_yaxes(autorange="reversed")
        dots.update_xaxes(title="Median delay in milliseconds, with 95% range")
        dots.update_layout(height=100 + 34 * len(network), margin={"l": 0, "t": 10})
        st.plotly_chart(dots, width="stretch")

with price_tab:
    st.subheader("What must each customer earn to repay a purchase price?")
    st.write(
        "The TellCo data has no revenue or costs. Every number here is your own assumption, "
        "and the starting values are examples, not estimates."
    )
    left, right = st.columns(2)
    price = left.number_input("Purchase price", min_value=1.0, value=10_000_000.0, step=500_000.0)
    count = left.number_input("Customers", min_value=1, value=int(summary["customers"]))
    margin = left.number_input("Monthly margin per customer", min_value=0.0, value=5.0)
    churn = right.slider("Customers lost each month (%)", 0.0, 10.0, 2.0, 0.1) / 100
    rate = right.slider("Yearly discount rate (%)", 0.0, 30.0, 10.0, 0.5) / 100
    years = right.slider("Years", 1, 15, 5)
    assumptions = Assumptions(int(count), churn, rate, years)
    needed = break_even_margin(assumptions, price)
    left, right = st.columns(2)
    left.metric("Monthly margin needed per customer", f"{needed:,.2f}")
    right.metric("Value of today's customers", f"{base_value(assumptions, margin):,.0f}")
    if margin >= needed:
        st.write("With these assumptions, today's customers alone would repay the price.")
    else:
        st.write("With these assumptions, today's customers alone would not repay the price.")

with data_tab:
    st.subheader("Can the data be trusted?")
    checks = pd.DataFrame(summary["checks"])
    checks["problem"] = checks["problem"].map({True: "Problem", False: "OK"})
    st.dataframe(
        checks.rename(columns={"name": "check", "problem": "result", "action": "what we do"}),
        hide_index=True,
    )
