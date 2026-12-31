"""Run settings, read from YAML."""

from dataclasses import dataclass, fields
from pathlib import Path

import yaml


@dataclass(frozen=True)
class Config:
    random_state: int = 0
    top_n: int = 10
    min_customers_per_handset: int = 100
    min_clusters: int = 2
    max_clusters: int = 6
    silhouette_sample: int = 5000
    stability_runs: int = 5
    min_stability: float = 0.8
    max_uniform_distance: float = 0.02
    split_quantile: float = 0.5
    folds: int = 5

    def __post_init__(self) -> None:
        if not 2 <= self.min_clusters <= self.max_clusters:
            raise ValueError("min_clusters must be at least 2 and no more than max_clusters")
        if not 0 < self.split_quantile < 1:
            raise ValueError("split_quantile must be between 0 and 1")


def load_config(path: Path | None) -> Config:
    if path is None:
        return Config()
    values = yaml.safe_load(path.read_text()) or {}
    unknown = set(values) - {field.name for field in fields(Config)}
    if unknown:
        raise ValueError(f"Unknown settings in {path}: {', '.join(sorted(unknown))}")
    return Config(**values)
