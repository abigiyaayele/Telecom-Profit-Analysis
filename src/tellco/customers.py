"""One row per customer, built from cleaned sessions."""

import pandas as pd

from tellco.schema import UNKNOWN


def customer_table(sessions: pd.DataFrame) -> pd.DataFrame:
    """Sessions, hours, traffic, typical network quality and most used handset per customer."""
    grouped = sessions.groupby("customer", sort=False)
    table = grouped.agg(
        sessions=("start", "size"),
        hours=("hours", "sum"),
        download=("download", "sum"),
        upload=("upload", "sum"),
        # Medians, because single sessions reach delays of more than a minute
        rtt_dl=("rtt_dl", "median"),
        speed_dl=("speed_dl", "median"),
        resent_dl=("resent_dl", "median"),
    )
    table["traffic"] = table["download"] + table["upload"]
    table = table.join(_main_handset(sessions))
    table["device"] = table["device"].fillna(UNKNOWN)
    return table


def _main_handset(sessions: pd.DataFrame) -> pd.DataFrame:
    """The handset with the most sessions; ties go to the one seen first."""
    known = sessions.dropna(subset=["handset"])
    counts = known.groupby(["customer", "handset"], sort=False).agg(
        uses=("start", "size"), maker=("maker", "first"), device=("device", "first")
    )
    counts = counts.reset_index().sort_values("uses", ascending=False, kind="stable")
    return counts.drop_duplicates("customer").set_index("customer")[["handset", "maker", "device"]]
