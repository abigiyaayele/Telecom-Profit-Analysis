"""Engagement, network experience and combined scores from 0 to 100.

Each score is the average percentile rank of its measures. The original brief used the distance
from the "worst" cluster, which also rises for customers who are even worse than that cluster.
"""

import pandas as pd

# Whether a higher value means a better experience
EXPERIENCE_DIRECTION = {"rtt_dl": False, "speed_dl": True, "resent_dl": False}
SEGMENTS = {
    (True, True): "Keep: active, better network",
    (True, False): "Fix first: active, poorer network",
    (False, True): "Grow: less active, better network",
    (False, False): "Watch: less active, poorer network",
}


def engagement_features(app_volumes_usable: bool) -> list[str]:
    return ["sessions", "hours", *(["traffic"] if app_volumes_usable else [])]


def _percentile(values: pd.Series, higher_is_better: bool = True) -> pd.Series:
    return values.rank(pct=True, ascending=higher_is_better) * 100


def score_customers(customers: pd.DataFrame, app_volumes_usable: bool) -> pd.DataFrame:
    """Scores and a segment per customer.

    A customer needs a measured delay and speed to get an experience score. Resent data is
    included when measured; it is missing for more than half of all sessions.
    """
    engagement = pd.DataFrame(
        {name: _percentile(customers[name]) for name in engagement_features(app_volumes_usable)}
    ).mean(axis=1)

    ranks = pd.DataFrame(
        {name: _percentile(customers[name], up) for name, up in EXPERIENCE_DIRECTION.items()}
    )
    measured = customers[["rtt_dl", "speed_dl"]].notna().all(axis=1)
    experience = ranks.mean(axis=1).where(measured)

    scores = pd.DataFrame(
        {
            "engagement": engagement,
            "experience": experience,
            "satisfaction_proxy": (engagement + experience) / 2,
        }
    )
    active = scores["engagement"] > scores["engagement"].median()
    served = scores["experience"] >= scores["experience"].median()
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
        speed_dl=("speed_dl", "median"),
    )
    table.insert(1, "share", table["customers"] / len(scored))
    order = [name for name in SEGMENTS.values() if name in table.index]
    return table.loc[order].reset_index()
