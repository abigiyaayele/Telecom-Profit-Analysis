import os
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from sqlalchemy import create_engine

from tellco.clean import (
    _one_spelling,
    clean,
    customer_code,
    device_kind,
    is_mobile_number,
    parse_time,
)
from tellco.load import SchemaError, read_database, read_file, standardise
from tellco.schema import APP_DL


def test_csv_excel_and_database_give_the_same_sessions(source, raw, tmp_path):
    small = source.head(50)
    expected = standardise(small)
    small.to_csv(tmp_path / "a.csv", index=False)
    small.to_excel(tmp_path / "a.xlsx", index=False)
    url = f"sqlite:///{tmp_path / 'a.db'}"
    small.to_sql("xdr_data", create_engine(url), index=False)

    for loaded in (
        read_file(tmp_path / "a.csv"),
        read_file(tmp_path / "a.xlsx"),
        read_database(url),
    ):
        pd.testing.assert_frame_equal(loaded, expected, check_dtype=False)
        assert loaded.attrs["synthetic"]


@pytest.mark.postgres
@pytest.mark.skipif("TEST_DATABASE_URL" not in os.environ, reason="no PostgreSQL server")
def test_postgresql_round_trip(source):
    url = os.environ["TEST_DATABASE_URL"]
    source.to_sql("tellco_test", create_engine(url), index=False, if_exists="replace")
    loaded = read_database(url, "tellco_test")
    # PostgreSQL may return the rows in another order, but cleaning must give the same result
    pd.testing.assert_frame_equal(
        clean(loaded, "salt").sessions, clean(standardise(source), "salt").sessions
    )


def test_identifiers_are_never_loaded(source):
    loaded = standardise(source.assign(IMSI=1.0, IMEI=2.0, **{"Bearer Id": 3.0}))
    assert not {"IMSI", "IMEI", "Bearer Id"} & set(loaded.columns)


def test_data_without_the_marker_is_not_called_synthetic(source):
    assert not standardise(source.drop(columns="Synthetic")).attrs["synthetic"]


def test_missing_column_is_named(source):
    with pytest.raises(SchemaError, match="Handset Type"):
        standardise(source.drop(columns="Handset Type"))


def test_text_in_a_number_column_is_rejected(source):
    broken = source.head(3).astype({"Netflix DL (Bytes)": object})
    broken.loc[0, "Netflix DL (Bytes)"] = "lots"
    with pytest.raises(SchemaError, match=r"Netflix DL .* 1 values"):
        standardise(broken)


def test_empty_source_unknown_type_and_missing_file(source, tmp_path):
    with pytest.raises(SchemaError, match="no rows"):
        standardise(source.head(0))
    (tmp_path / "a.parquet").touch()
    with pytest.raises(ValueError, match="CSV or Excel"):
        read_file(tmp_path / "a.parquet")
    with pytest.raises(FileNotFoundError, match="data/README"):
        read_file(tmp_path / "nothing.csv")


def test_missing_table_is_named(tmp_path):
    with pytest.raises(SchemaError, match="xdr_data"):
        read_database(f"sqlite:///{tmp_path / 'empty.db'}")


def test_times_are_read_in_both_formats():
    values = pd.Series(["4/9/2019 13:04", "2019-04-09 13:04:00", None, "rubbish"])
    parsed = parse_time(values, pd.Series([235.0, 0.0, np.nan, 0.0]))
    assert parsed[0] == pd.Timestamp("2019-04-09 13:04:00.235")
    assert parsed[1] == pd.Timestamp("2019-04-09 13:04")
    assert parsed[2:].isna().all()


def test_duration_matches_a_real_session():
    """The first TellCo row lasts 21 days, which its "(ms)" column gives as 1,823,652."""
    start = parse_time(pd.Series(["4/4/2019 12:01"]), pd.Series([770.0]))
    end = parse_time(pd.Series(["4/25/2019 14:35"]), pd.Series([662.0]))
    seconds = (end - start).dt.total_seconds().item()
    assert seconds == pytest.approx(1_823_652, abs=60)


def test_machine_and_foreign_numbers_are_not_personal():
    phones = pd.Series([33_664_962_239, 33_760_627_129, 33_145_000_000, 882_397_100_000_000])
    assert is_mobile_number(phones).tolist() == [True, True, False, False]


def test_routers_are_told_apart_from_phones():
    names = {
        ("Huawei", "Huawei B528S-23A"): "router",
        ("Huawei", "Huawei E5180"): "router",
        ("Asustek", "Asustek Wireless-Ac1200 Lte Router"): "router",
        ("TP-Link Technologies Co Ltd", "Tp-Link M7350"): "router",
        ("Huawei", "Huawei P20 Lite Huawei Nova 3E"): "phone",
        ("Apple", "Apple iPhone 7 (A1778)"): "phone",
        (None, None): "unknown",
    }
    maker, handset = (pd.Series(part, dtype=object) for part in zip(*names, strict=True))
    assert device_kind(maker, handset).tolist() == list(names.values())


def test_maker_spelling_is_unified():
    names = pd.Series(["Asustek", "ASUSTeK", "Asustek", None, "LG"], dtype=object)
    assert _one_spelling(names).fillna("-").tolist() == ["Asustek"] * 3 + ["-", "LG"]


def test_every_dropped_row_is_counted(raw):
    result = clean(raw, "salt")
    assert len(result.sessions) + sum(result.dropped.values()) == len(raw)
    assert result.dropped["no start or end time"] == 1
    assert result.dropped["exact copy of another row"] == 3
    assert result.dropped["not a personal mobile number"] > 0


def test_row_order_does_not_matter(raw):
    shuffled = raw.sample(frac=1, random_state=1)
    pd.testing.assert_frame_equal(clean(shuffled, "a").sessions, clean(raw, "a").sessions)


def test_download_includes_other(sessions):
    np.testing.assert_allclose(sessions["download"], sessions[APP_DL].sum(axis=1))
    assert (sessions["download"] >= sessions["other_dl"]).all()


def test_zero_delay_and_undefined_handset_become_missing(raw):
    row = raw.dropna(subset=["phone"]).head(2).copy()
    row["rtt_dl"], row["handset"] = [0.0, 40.0], ["undefined", "Phone"]
    cleaned = clean(row, "salt").sessions
    assert cleaned["rtt_dl"].isna().tolist() == [True, False]
    assert cleaned["handset"].isna().tolist() == [True, False]


def test_customer_codes_hide_numbers_and_depend_on_the_salt():
    phone = pd.Series([33_600_000_001.0, 33_600_000_002.0, 33_600_000_001.0])
    first, again, other = (customer_code(phone, s) for s in ("a", "a", "b"))
    assert first.equals(again)
    assert first[0] == first[2] != first[1]
    assert not set(first) & set(other)
    assert not first.str.contains("336000").any()


def test_no_salt_means_a_new_secret_each_time():
    phone = pd.Series([33_600_000_001.0])
    assert customer_code(phone, None)[0] != customer_code(phone, None)[0]


def test_nothing_left_after_cleaning_is_an_error(raw):
    with pytest.raises(ValueError, match="No usable sessions"):
        clean(raw.assign(phone=np.nan))


def test_source_files_are_ignored_by_git():
    rules = (Path(__file__).parents[1] / ".gitignore").read_text().splitlines()
    assert {"/data/*", "/outputs/", ".env"} <= set(rules)
