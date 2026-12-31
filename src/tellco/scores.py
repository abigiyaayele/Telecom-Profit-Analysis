"""Engagement, network experience and combined scores from 0 to 100.

Scores are percentile ranks. The original brief used the distance
from the "worst" cluster, which also rises for customers who are even worse than that cluster.
"""

import pandas as pd

from tellco.schema import ROUTER

SEGMENTS = {
    (True, True): "Keep: active, shorter delay",
    (True, False): "Fix first: active, longer delay",
    (False, True): "Grow: less active, shorter delay",
    (False, False): "Watch: less active, longer delay",
}


def engagement_features(app_volumes_usable: bool) -> list[str]:
    return ["sessions", "hours", *(["traffic"] if app_volumes_usable else [])]


def score_customers(customers: pd.DataFrame, app_volumes_usable: bool) -> pd.DataFrame:
    """Scores and a segment per customer.

    Experience is the network delay, ranked against customers with the same kind of device:
    routers have longer delays than phones, whatever the service is like. Average speed and
    resent data are left out because they mostly show how much a customer was downloading.
    """
    engagement = (
        customers[engagement_features(app_volumes_usable)].rank(pct=True).mean(axis=1) * 100
    )
    delay = customers.groupby("device")["rtt_dl"]
    experience = delay.rank(pct=True, ascending=False) * 100

    scores = pd.DataFrame(
        {
            "engagement": engagement,
            "experience": experience,
            "satisfaction_proxy": (engagement + experience) / 2,
        }
    )
    measured = customers["rtt_dl"].notna()
    active = engagement > engagement.median()
    served = customers["rtt_dl"] <= delay.transform("median")
    scores["segment"] = [
        SEGMENTS[key] if known else None
        for key, known in zip(zip(active, served, strict=True), measured, strict=True)
    ]
    return scores


def segment_table(customers: pd.DataFrame, scores: pd.DataFrame) -> pd.DataFrame:
    scored = customers.join(scores).dropna(subset=["segment"])
    table = scored.groupby("segment").agg(
        customers=("sessions", "size"),
        sessions=("sessions", "mean"),
        hours=("hours", "median"),
        rtt_dl=("rtt_dl", "median"),
        routers=("device", lambda kind: (kind == ROUTER).mean()),
    )
    table.insert(1, "share", table["customers"] / len(scored))
    order = [name for name in SEGMENTS.values() if name in table.index]
    return table.loc[order].reset_index()
