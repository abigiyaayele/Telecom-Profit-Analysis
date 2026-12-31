import numpy as np
import pandas as pd
import pytest

from tellco import overview
from tellco.clean import clean
from tellco.clusters import cluster, profile
from tellco.config import Config
from tellco.customers import customer_table
from tellco.handsets import compare_handsets
from tellco.load import standardise
from tellco.repeat_use import (
    BASELINE,
    FEATURES,
    analyse_repeat_use,
    build_dataset,
    predict,
    save_model,
)
from tellco.scores import score_customers, segment_table
from tellco.store import save_scores
from tellco.synthetic import make_sessions


@pytest.fixture(scope="module")
def customers(sessions):
    return customer_table(sessions)


def test_customer_table_adds_up(sessions, customers):
    assert customers.index.is_unique
    assert customers["sessions"].sum() == len(sessions)
    assert customers["hours"].sum() == pytest.approx(sessions["hours"].sum())
    assert customers["download"].sum() == pytest.approx(sessions["download"].sum())


def test_main_handset_is_the_most_used():
    start = pd.Timestamp("2019-04-01")
    sessions = pd.DataFrame(
        {
            "customer": ["a", "a", "a", "b"],
            "handset": ["Old", "New", "New", None],
            "maker": ["M1", "M2", "M2", None],
            "device": ["phone", "phone", "phone", "unknown"],
            "start": start,
            **dict.fromkeys(
                ["hours", "download", "upload", "rtt_dl", "speed_dl", "resent_dl"], 1.0
            ),
        }
    )
    table = customer_table(sessions)
    assert table.loc["a", ["handset", "maker"]].tolist() == ["New", "M2"]
    assert table["device"].tolist() == ["phone", "unknown"]
    assert pd.isna(table.loc["b", "handset"])


def test_overview_tables(sessions, customers):
    makers = overview.top_makers(customers, 10)
    assert makers["share"].sum() == pytest.approx(1)
    assert makers["customers"].is_monotonic_decreasing
    phones = (customers["device"] == "phone").sum()
    assert makers["customers"].sum() == phones < len(customers)
    assert overview.devices(customers)["customers"].sum() == len(customers)
    by_maker = overview.top_handsets_by_maker(customers, makers=2, handsets=3)
    assert len(by_maker) == 6
    apps = overview.app_traffic(sessions)
    assert len(apps) == 7
    assert set(apps["app"].head(2)) == {"gaming", "other"}
    assert overview.sessions_by_day(sessions)["sessions"].sum() == len(sessions)


def test_deciles_stay_equal_when_durations_tie(customers):
    """Regression: ties at 24 hours left the original with nine groups of unequal size."""
    tied = customers.assign(hours=24.0)
    deciles = overview.usage_deciles(tied)
    assert len(deciles) == 10
    assert deciles["customers"].max() - deciles["customers"].min() <= 1
    assert deciles["traffic_share"].sum() == pytest.approx(1)


def _blobs(centres: list[float], size: int = 100) -> pd.DataFrame:
    rng = np.random.default_rng(1)
    values = np.concatenate([rng.normal(c, 0.05, (size, 2)) for c in centres])
    return pd.DataFrame(np.expm1(values), columns=["sessions", "hours"])


def test_clustering_finds_planted_groups_and_orders_them(config):
    features = _blobs([3, 1, 2])
    result = cluster(features, config)
    assert result.k == 3
    assert result.stable
    # The groups were planted as high, low, middle
    assert [result.labels.iloc[i] for i in (0, 100, 200)] == [3, 1, 2]
    assert profile(features, result.labels)["median_hours"].is_monotonic_increasing


def test_identical_customers_cannot_be_grouped(config):
    with pytest.raises(ValueError, match="too similar"):
        cluster(pd.DataFrame({"a": [1.0] * 10}), config)


def test_scores_reward_low_delay_for_the_same_kind_of_device():
    table = pd.DataFrame(
        {
            "sessions": [1, 5, 9, 9],
            "hours": [1.0, 5.0, 9.0, 9.0],
            "traffic": [9.0, 5.0, 1.0, 1.0],
            "rtt_dl": [20.0, 50.0, 90.0, 95.0],
            "device": ["phone", "phone", "phone", "router"],
        }
    )
    scores = score_customers(table, app_volumes_usable=False)
    assert scores["experience"].head(3).is_monotonic_decreasing
    assert scores["engagement"].is_monotonic_increasing
    assert scores.loc[2, "segment"].startswith("Fix first")
    # The only router has the longest delay, but nothing comparable is faster
    assert scores.loc[3, "segment"].startswith("Keep")
    # Traffic counts only when it can be trusted; here it runs the other way
    trusted = score_customers(table, app_volumes_usable=True)
    assert trusted.loc[2, "engagement"] < scores.loc[2, "engagement"]


def test_scores_stay_in_range_and_unmeasured_customers_get_none(customers):
    scores = score_customers(customers, app_volumes_usable=False)
    numbers = scores.drop(columns="segment")
    assert numbers.min().min() >= 0
    assert numbers.max().max() <= 100
    unmeasured = customers["rtt_dl"].isna()
    assert unmeasured.any()
    assert (
        scores.loc[unmeasured, ["experience", "satisfaction_proxy", "segment"]]
        .isna()
        .all(axis=None)
    )
    assert segment_table(customers, scores)["share"].sum() == pytest.approx(1)


def test_handset_comparison_finds_a_planted_difference(customers, config):
    config = Config(min_customers_per_handset=20)
    phones = customers[customers["device"] == "phone"]
    slow = customers["handset"] == phones["handset"].mode()[0]
    changed = customers.assign(rtt_dl=customers["rtt_dl"].where(~slow, customers["rtt_dl"] * 5))

    def effect(table):
        tests = compare_handsets(table, config).tests.set_index("metric")
        return tests.loc["rtt_dl", "effect_size"]

    assert effect(customers) < 0.05 < effect(changed)


def test_no_handset_with_enough_customers(customers):
    result = compare_handsets(customers, Config(min_customers_per_handset=10_000))
    assert result.table.empty
    assert result.tests.empty


def _sessions(delay_effect: float) -> pd.DataFrame:
    source = make_sessions(2500, seed=3, delay_effect=delay_effect)
    return clean(standardise(source), "test").sessions


def test_repeat_use_detects_a_planted_network_effect_and_no_false_one(config):
    planted = analyse_repeat_use(_sessions(1.0), config)
    assert planted.network_gain_low > 0
    assert planted.slow_phones.high < 1
    odds = planted.odds.set_index("feature")["odds_ratio"]
    assert odds["rtt_dl"] < 0.9

    nothing = analyse_repeat_use(_sessions(0.0), config)
    assert nothing.network_gain_low < 0 < nothing.network_gain_high
    assert nothing.slow_phones.low < 1 < nothing.slow_phones.high


def test_routers_do_not_make_the_network_look_important(config):
    """Regression: routers have longer delays and return more, which first looked like a
    network effect in the TellCo data."""
    result = analyse_repeat_use(_sessions(0.0), config)
    returned = result.by_device.set_index("device")["came_back"]
    assert returned["Routers"] > returned["Phones and unknown devices"] + 0.1
    auc = result.scores.set_index("model")["auc"]
    assert auc[BASELINE] > auc["Logistic, usage only"] + 0.01
    assert result.network_gain < 0.01


def test_features_use_nothing_from_after_the_split(sessions, config):
    features, _, split = build_dataset(sessions, config)
    after = sessions["end"] > split
    changed = sessions.assign(
        rtt_dl=sessions["rtt_dl"].where(~after, 9e9), hours=sessions["hours"].where(~after, 9e9)
    )
    again, _, _ = build_dataset(changed, config)
    pd.testing.assert_frame_equal(features, again)
    assert (features["days_since_last"] >= 0).all()


def test_too_few_returning_customers_is_an_error(sessions, config):
    with pytest.raises(ValueError, match="Too few customers"):
        analyse_repeat_use(sessions.drop_duplicates("customer"), config)


def test_model_reloads_with_the_same_predictions(sessions, config, tmp_path):
    result = analyse_repeat_use(sessions, config)
    features, _, _ = build_dataset(sessions, config)
    save_model(result, tmp_path / "m.joblib", synthetic=True)
    chance = predict(tmp_path / "m.joblib", features)
    np.testing.assert_allclose(chance, result.model.predict_proba(features)[:, 1])
    assert chance.between(0, 1).all()
    with pytest.raises(ValueError, match="rtt_dl"):
        predict(tmp_path / "m.joblib", features.drop(columns="rtt_dl"))
    with pytest.raises(ValueError, match="negative"):
        predict(tmp_path / "m.joblib", features.assign(hours=-1))
    assert list(features) == FEATURES


def test_saving_scores_twice_replaces_them(customers, tmp_path):
    scores = score_customers(customers, app_volumes_usable=False)
    url = f"sqlite:///{tmp_path / 's.db'}"
    save_scores(scores, url)
    assert save_scores(scores.head(10), url) == 10
    stored = pd.read_sql("customer_scores", url)
    assert len(stored) == 10
    assert stored["customer"].tolist() == scores.index[:10].tolist()
