"""Do customers with a poorer network come back less often?

The sessions are split at one point in time. Everything known about a customer before the split
is used to predict whether they start another session after it. The data covers a few days, so
this is repeat use, not churn. It shows an association, not that the network is the cause.

The kind of device is part of the baseline. Routers come back far more often than phones and have
longer delays, so without it the network would get credit for what the device explains.
"""

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score
from sklearn.model_selection import StratifiedKFold
from sklearn.pipeline import Pipeline, make_pipeline
from sklearn.preprocessing import FunctionTransformer, StandardScaler

from tellco.config import Config
from tellco.customers import customer_table
from tellco.schema import PHONE, ROUTER

USAGE = ["sessions", "hours", "days_since_last"]
DEVICE = ["is_router"]
NETWORK = ["rtt_dl", "speed_dl", "resent_dl"]
FEATURES = [*USAGE, *DEVICE, *NETWORK]


BASELINE = "Logistic, usage and device"
FULL = "Logistic, usage, device and network"


@dataclass(frozen=True)
class SlowPhones:
    """Phone customers by network delay, and the slowest fifth against the rest."""

    table: pd.DataFrame
    odds_ratio: float
    low: float
    high: float


@dataclass(frozen=True)
class RepeatUse:
    split: pd.Timestamp
    customers: int
    return_rate: float
    scores: pd.DataFrame
    network_gain: float
    network_gain_low: float
    network_gain_high: float
    odds: pd.DataFrame
    by_device: pd.DataFrame
    slow_phones: SlowPhones | None
    model: Pipeline


def build_dataset(
    sessions: pd.DataFrame, config: Config
) -> tuple[pd.DataFrame, pd.Series, pd.Timestamp]:
    """Features from sessions that ended before the split, and whether the customer returned.

    Sessions still open at the split are left out of the features: their length and quality
    would include information from after it.
    """
    split = sessions["start"].quantile(config.split_quantile)
    before = sessions[sessions["end"] <= split]
    features = customer_table(before)
    last_end = before.groupby("customer")["end"].max()
    features["days_since_last"] = (split - last_end).dt.total_seconds() / 86400
    features["is_router"] = (features["device"] == ROUTER).astype(int)
    later = set(sessions.loc[sessions["start"] > split, "customer"])
    returned = pd.Series(features.index.isin(later), index=features.index, name="returned")
    return features[FEATURES], returned.astype(int), split


def _logistic() -> Pipeline:
    return make_pipeline(
        SimpleImputer(strategy="median", add_indicator=True),
        FunctionTransformer(np.log1p, feature_names_out="one-to-one"),
        StandardScaler(),
        LogisticRegression(max_iter=1000),
    ).set_output(transform="pandas")


def _models(seed: int) -> dict[str, tuple[Any, list[str]]]:
    return {
        "Average return rate": (DummyClassifier(strategy="prior"), USAGE),
        "Logistic, usage only": (_logistic(), USAGE),
        BASELINE: (_logistic(), [*USAGE, *DEVICE]),
        FULL: (_logistic(), FEATURES),
        "Boosted trees, everything": (
            HistGradientBoostingClassifier(random_state=seed),
            FEATURES,
        ),
    }


def _gain_interval(
    y: np.ndarray, base: np.ndarray, full: np.ndarray, seed: int, draws: int = 500
) -> tuple[float, float]:
    """95% range for the improvement, from resampling customers."""
    rng = np.random.default_rng(seed)
    gains = []
    for _ in range(draws):
        pick = rng.integers(0, len(y), len(y))
        if 0 < y[pick].sum() < len(y):
            gains.append(roc_auc_score(y[pick], full[pick]) - roc_auc_score(y[pick], base[pick]))
    low, high = np.quantile(gains, [0.025, 0.975])
    return float(low), float(high)


def compare_slow_phones(
    x: pd.DataFrame, y: pd.Series, seed: int, draws: int = 100
) -> SlowPhones | None:
    """Do phone customers with the longest delays come back less often?

    A model that assumes a straight line can miss a problem that only affects the worst-served
    customers. The odds ratio compares customers with similar time connected, days since the
    last session and number of sessions.
    """
    measured = x["rtt_dl"].notna()
    x, y = x[measured], y[measured]
    if len(y) < 500 or x["rtt_dl"].nunique() < 5:
        return None
    fifth = pd.qcut(x["rtt_dl"].rank(method="first"), 5, labels=range(1, 6)).astype(int)
    table = (
        pd.DataFrame({"fifth": fifth, "rtt_dl": x["rtt_dl"], "returned": y})
        .groupby("fifth")
        .agg(
            customers=("returned", "size"),
            shortest=("rtt_dl", "min"),
            longest=("rtt_dl", "max"),
            came_back=("returned", "mean"),
        )
        .reset_index()
    )

    def bands(values: pd.Series, count: int) -> pd.DataFrame:
        return pd.get_dummies(pd.qcut(values, count, labels=False, duplicates="drop"))

    parts = [bands(x["hours"], 10), bands(x["days_since_last"], 5), x["sessions"].clip(upper=4)]
    design = pd.concat([*parts, fifth == 5], axis=1).to_numpy(dtype=float)
    target = y.to_numpy()

    def odds(rows: np.ndarray) -> float:
        model = LogisticRegression(max_iter=1000).fit(design[rows], target[rows])
        return float(np.exp(model.coef_[0][-1]))

    rng = np.random.default_rng(seed)
    everyone = np.arange(len(target))
    draws_odds = [odds(rng.choice(everyone, len(everyone))) for _ in range(draws)]
    low, high = np.quantile(draws_odds, [0.025, 0.975])
    return SlowPhones(table, odds(everyone), float(low), float(high))


def analyse_repeat_use(sessions: pd.DataFrame, config: Config) -> RepeatUse:
    x, y, split = build_dataset(sessions, config)
    device = sessions.drop_duplicates("customer").set_index("customer")["device"]
    phone = device.reindex(x.index) == PHONE
    smallest = int(y.value_counts().reindex([0, 1], fill_value=0).min())
    if smallest < config.folds:
        raise ValueError(f"Too few customers to compare: the smaller group has {smallest}")

    # Every customer is predicted by a model that has not seen them
    folds = list(
        StratifiedKFold(config.folds, shuffle=True, random_state=config.random_state).split(x, y)
    )
    predictions, rows = {}, []
    for name, (model, columns) in _models(config.random_state).items():
        predicted = np.zeros(len(y))
        for train, test in folds:
            model.fit(x.iloc[train][columns], y.iloc[train])
            predicted[test] = model.predict_proba(x.iloc[test][columns])[:, 1]
        predictions[name] = predicted
        rows.append(
            {
                "model": name,
                # Predictions from separate folds are only comparable within a fold for the
                # constant baseline, so its value is set to what a constant earns.
                "auc": 0.5 if isinstance(model, DummyClassifier) else roc_auc_score(y, predicted),
                "average_precision": y.mean()
                if isinstance(model, DummyClassifier)
                else average_precision_score(y, predicted),
                "brier": brier_score_loss(y, predicted),
            }
        )
    scores = pd.DataFrame(rows)

    base, full = predictions[BASELINE], predictions[FULL]
    low, high = _gain_interval(y.to_numpy(), base, full, config.random_state)

    final = _logistic().fit(x, y)
    weights = final[-1].coef_[0]
    names = final[:-1].get_feature_names_out()
    odds = pd.DataFrame({"feature": names, "odds_ratio": np.exp(weights)})
    by_device = (
        y.groupby(x["is_router"].map({1: "Routers", 0: "Phones and unknown devices"}))
        .agg(customers="size", came_back="mean")
        .rename_axis("device")
        .reset_index()
    )
    return RepeatUse(
        split=split,
        customers=len(y),
        return_rate=float(y.mean()),
        scores=scores,
        network_gain=float(roc_auc_score(y, full) - roc_auc_score(y, base)),
        network_gain_low=low,
        network_gain_high=high,
        odds=odds,
        by_device=by_device,
        slow_phones=compare_slow_phones(x[phone], y[phone], config.random_state),
        model=final,
    )


def save_model(result: RepeatUse, path: Path, synthetic: bool) -> None:
    joblib.dump({"model": result.model, "features": FEATURES, "synthetic": synthetic}, path)


def predict(path: Path, customers: pd.DataFrame) -> pd.Series:
    """Chance that each customer returns. Only load model files you created yourself."""
    saved = joblib.load(path)
    missing = [name for name in saved["features"] if name not in customers.columns]
    if missing:
        raise ValueError(f"Missing columns: {', '.join(missing)}")
    values = customers[saved["features"]].astype(float)
    if (values < 0).any().any():
        raise ValueError("Values cannot be negative")
    chance = saved["model"].predict_proba(values)[:, 1]
    return pd.Series(chance, index=customers.index, name="chance_of_return")
