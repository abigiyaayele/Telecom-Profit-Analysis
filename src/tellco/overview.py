"""Who the customers are: handsets, manufacturers, usage levels and traffic by app."""

import pandas as pd

from tellco.schema import APPS


def _counts(names: pd.Series, top_n: int) -> pd.DataFrame:
    counts = names.value_counts()
    table = pd.DataFrame({"customers": counts, "share": counts / counts.sum()})
    return table.head(top_n).rename_axis(names.name).reset_index()


def top_makers(customers: pd.DataFrame, top_n: int) -> pd.DataFrame:
    return _counts(customers["maker"].dropna(), top_n)


def top_handsets(customers: pd.DataFrame, top_n: int) -> pd.DataFrame:
    return _counts(customers["handset"].dropna(), top_n)


def top_handsets_by_maker(
    customers: pd.DataFrame, makers: int = 3, handsets: int = 5
) -> pd.DataFrame:
    parts = []
    for maker in top_makers(customers, makers)["maker"]:
        part = top_handsets(customers[customers["maker"] == maker], handsets)
        parts.append(part.assign(maker=maker)[["maker", "handset", "customers", "share"]])
    return pd.concat(parts, ignore_index=True)


def usage_deciles(customers: pd.DataFrame) -> pd.DataFrame:
    """Ten equal groups of customers by total time connected, with their share of traffic.

    Ranking first keeps the groups equal: many sessions are cut off at exactly 24 hours, and
    those ties merged two groups in the original notebook.
    """
    decile = pd.qcut(customers["hours"].rank(method="first"), 10, labels=range(1, 11))
    table = customers.groupby(decile, observed=True).agg(
        customers=("hours", "size"),
        median_hours=("hours", "median"),
        sessions=("sessions", "mean"),
        traffic=("traffic", "sum"),
    )
    table["traffic_share"] = table.pop("traffic") / customers["traffic"].sum()
    return table.rename_axis("decile").reset_index()


def app_traffic(sessions: pd.DataFrame) -> pd.DataFrame:
    """Traffic for all seven apps; the original chart compared only three of them."""
    rows = [
        {"app": app, "bytes": float(sessions[[f"{app}_dl", f"{app}_ul"]].sum().sum())}
        for app in APPS
    ]
    table = pd.DataFrame(rows).sort_values("bytes", ascending=False, ignore_index=True)
    table["share"] = table["bytes"] / table["bytes"].sum()
    return table


def sessions_by_day(sessions: pd.DataFrame) -> pd.DataFrame:
    """Shows which days the data really covers."""
    days = sessions["start"].dt.date.value_counts().sort_index()
    return days.rename_axis("day").rename("sessions").reset_index()
