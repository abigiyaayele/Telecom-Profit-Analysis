from pathlib import Path

import pandas as pd
import pytest

from tellco.clean import clean
from tellco.config import Config
from tellco.load import standardise
from tellco.pipeline import run
from tellco.synthetic import make_sessions


@pytest.fixture(scope="session")
def config() -> Config:
    return Config(
        stability_runs=2,
        silhouette_sample=500,
        max_clusters=4,
        max_uniform_distance=0.06,
        min_customers_per_handset=20,
    )


@pytest.fixture(scope="session")
def source() -> pd.DataFrame:
    """Made-up data with the source's column names."""
    return make_sessions(customers=800)


@pytest.fixture(scope="session")
def raw(source: pd.DataFrame) -> pd.DataFrame:
    return standardise(source)


@pytest.fixture(scope="session")
def sessions(raw: pd.DataFrame) -> pd.DataFrame:
    return clean(raw, salt="test").sessions


@pytest.fixture(scope="session")
def output(raw: pd.DataFrame, config: Config, tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Results of one complete run."""
    folder = tmp_path_factory.mktemp("run")
    run(raw, folder, config, salt="test")
    return folder
