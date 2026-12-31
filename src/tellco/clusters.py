"""K-means groups, with the number of groups chosen by quality and repeatability."""

from dataclasses import dataclass

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.metrics import adjusted_rand_score, silhouette_score
from sklearn.preprocessing import StandardScaler

from tellco.config import Config


@dataclass(frozen=True)
class Clustering:
    labels: pd.Series  # 1 is the group with the lowest values
    choices: pd.DataFrame
    k: int
    stable: bool


def _fit(points: np.ndarray, k: int, seed: int) -> KMeans:
    return KMeans(n_clusters=k, n_init=5, random_state=seed).fit(points)


def _stability(points: np.ndarray, reference: np.ndarray, k: int, config: Config) -> float:
    """Average agreement between the full result and refits on random halves of the data."""
    rng = np.random.default_rng(config.random_state)
    scores = []
    for run in range(config.stability_runs):
        half = rng.choice(len(points), len(points) // 2, replace=False)
        refit = _fit(points[half], k, seed=config.random_state + run + 1)
        scores.append(adjusted_rand_score(reference, refit.predict(points)))
    return float(np.mean(scores))


def cluster(features: pd.DataFrame, config: Config) -> Clustering:
    """Group customers on features that are never negative and have long tails.

    Of the choices that repeat reliably, the one with the best silhouette wins. If none do, the
    best silhouette is used and the result is marked as unstable.
    """
    points = StandardScaler().fit_transform(np.log1p(features))
    distinct = len(np.unique(points, axis=0))
    if distinct < config.min_clusters:
        raise ValueError("Customers are too similar to form groups")

    rows, labels = [], {}
    for k in range(config.min_clusters, min(config.max_clusters, distinct - 1) + 1):
        model = _fit(points, k, config.random_state)
        labels[k] = model.labels_
        rows.append(
            {
                "k": k,
                "inertia": float(model.inertia_),
                "silhouette": float(
                    silhouette_score(
                        points,
                        model.labels_,
                        sample_size=min(config.silhouette_sample, len(points)),
                        random_state=config.random_state,
                    )
                ),
                "stability": _stability(points, model.labels_, k, config),
            }
        )
    choices = pd.DataFrame(rows)
    reliable = choices[choices["stability"] >= config.min_stability]
    candidates = reliable if len(reliable) else choices
    k = int(candidates.loc[candidates["silhouette"].idxmax(), "k"])

    # K-means numbers its groups at random, so renumber them from low to high
    average = pd.Series(points.mean(axis=1)).groupby(labels[k]).mean().sort_values()
    order = {old: new for new, old in enumerate(average.index, start=1)}
    ordered = pd.Series(labels[k], index=features.index).map(order)
    return Clustering(ordered, choices, k, stable=len(reliable) > 0)


def profile(features: pd.DataFrame, labels: pd.Series) -> pd.DataFrame:
    grouped = features.groupby(labels)
    table = grouped.median().add_prefix("median_")
    table.insert(0, "customers", grouped.size())
    table.insert(1, "share", table["customers"] / len(features))
    return table.rename_axis("group").reset_index()
