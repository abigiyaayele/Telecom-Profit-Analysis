"""Turn raw sessions into rows that can be analysed, and count every row that is dropped."""

import hashlib
import hmac
import logging
import secrets
from dataclasses import dataclass

import numpy as np
import pandas as pd

from tellco.schema import (
    APP_DL,
    APP_UL,
    PHONE,
    ROUTER,
    ROUTER_HANDSETS,
    ROUTER_MAKERS,
    UNKNOWN,
)

log = logging.getLogger(__name__)

SOURCE_TIME_FORMAT = "%m/%d/%Y %H:%M"


@dataclass(frozen=True)
class CleanResult:
    sessions: pd.DataFrame
    dropped: dict[str, int]


def parse_time(values: pd.Series, milliseconds: pd.Series) -> pd.Series:
    """Read times in the source format, or ISO times from a database that already parsed them."""
    if pd.api.types.is_datetime64_any_dtype(values):
        parsed = values
    else:
        parsed = pd.to_datetime(values, format=SOURCE_TIME_FORMAT, errors="coerce")
        unread = parsed.isna() & values.notna()
        if unread.any():
            parsed = parsed.fillna(
                pd.to_datetime(values[unread], format="ISO8601", errors="coerce")
            )
    return parsed + pd.to_timedelta(milliseconds.fillna(0), unit="ms")


def is_mobile_number(phone: pd.Series) -> pd.Series:
    """French mobile numbers: country code 33, then 6 or 7, then eight digits.

    Longer numbers in the data belong to SIM cards in machines such as routers and meters.
    """
    return phone.between(33_600_000_000, 33_799_999_999)


def customer_code(phone: pd.Series, salt: str | None) -> pd.Series:
    """Replace phone numbers with codes that cannot be reversed without the salt.

    A plain hash would not be enough: there are few enough phone numbers to try them all.
    """
    if not salt:
        log.info("TELLCO_ID_SALT is not set, so customer codes will differ in the next run")
    key = (salt or secrets.token_hex(32)).encode()
    codes = {
        number: hmac.new(key, str(int(number)).encode(), hashlib.sha256).hexdigest()[:16]
        for number in phone.unique()
    }
    return phone.map(codes)


def clean(raw: pd.DataFrame, salt: str | None = None) -> CleanResult:
    dropped: dict[str, int] = {}

    def keep(frame: pd.DataFrame, mask: pd.Series, reason: str) -> pd.DataFrame:
        dropped[reason] = int((~mask).sum())
        return frame[mask]

    frame = raw.copy()
    frame["start"] = parse_time(frame["start"], frame.pop("start_ms"))
    frame["end"] = parse_time(frame["end"], frame.pop("end_ms"))
    frame["hours"] = (frame["end"] - frame["start"]).dt.total_seconds() / 3600

    frame = keep(frame, frame["start"].notna() & frame["end"].notna(), "no start or end time")
    frame = keep(frame, frame["hours"] >= 0, "ends before it starts")
    frame = keep(frame, ~frame.duplicated(), "exact copy of another row")
    frame = keep(frame, frame["phone"].notna(), "no phone number")
    frame = keep(frame, is_mobile_number(frame["phone"]), "not a personal mobile number")
    if frame.empty:
        raise ValueError(f"No usable sessions are left after cleaning: {dropped}")

    # Databases return rows in any order, which would change ties, folds and starting points
    frame = frame.sort_values(["start", "end", "phone", "youtube_dl"])
    frame = frame.assign(
        customer=customer_code(frame["phone"], salt),
        # Recalculated, because the source's download total leaves out "Other"
        download=frame[APP_DL].sum(axis=1),
        upload=frame[APP_UL].sum(axis=1),
        # A round trip cannot take no time, so zero means it was not measured
        rtt_dl=frame["rtt_dl"].replace(0, np.nan),
        maker=_one_spelling(_known(frame["maker"])),
        handset=_known(frame["handset"]),
    ).drop(columns=["phone", "dur_ms_column", "dur_ms_1_column", "total_dl", "total_ul"])

    frame["device"] = device_kind(frame["maker"], frame["handset"])

    log.info("Kept %s sessions, dropped %s", f"{len(frame):,}", dropped)
    return CleanResult(frame.reset_index(drop=True), dropped)


def _known(names: pd.Series) -> pd.Series:
    names = names.astype("string").str.strip()
    return names.mask(names.str.lower().isin(["undefined", ""])).astype(object)


def _one_spelling(names: pd.Series) -> pd.Series:
    """Use the most common spelling where names differ only in capitals, such as ASUSTeK."""
    key = names.str.lower()
    common = names.groupby(key).agg(lambda group: group.value_counts().index[0])
    return key.map(common)


def device_kind(maker: pd.Series, handset: pd.Series) -> pd.Series:
    """Phones (including tablets), routers (including hotspots and modems), or unknown."""
    router = handset.str.contains(ROUTER_HANDSETS, case=False, na=False) | maker.str.contains(
        ROUTER_MAKERS, case=False, na=False
    )
    kind = pd.Series(np.where(router, ROUTER, PHONE), index=handset.index, dtype=object)
    return kind.where(handset.notna(), UNKNOWN)
