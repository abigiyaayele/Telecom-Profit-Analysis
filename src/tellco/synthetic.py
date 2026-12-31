"""Made-up sessions with the structure and faults of the TellCo file.

For tests and the demo only. Nothing learned from this data says anything about TellCo.
"""

import numpy as np
import pandas as pd

from tellco.schema import APPS, SOURCE_COLUMNS, SYNTHETIC_MARKER

_SOURCE = {short: name for name, short in SOURCE_COLUMNS.items()}
_MAX_BYTES = {
    "social_media": (3.6e6, 6.6e4),
    "google": (1.1e7, 4.1e6),
    "email": (3.6e6, 9.4e5),
    "youtube": (2.3e7, 2.2e7),
    "netflix": (2.3e7, 2.2e7),
    "gaming": (8.4e8, 1.7e7),
    "other": (8.4e8, 1.7e7),
}


def make_sessions(
    customers: int = 3000,
    seed: int = 0,
    generated_apps: bool = True,
    delay_effect: float = 0.0,
) -> pd.DataFrame:
    """Build a raw table.

    `generated_apps` copies the real file's evenly spread app volumes; otherwise volumes have the
    long tail of real usage. `delay_effect` makes customers with high delay return less often.
    """
    rng = np.random.default_rng(seed)
    delay = rng.lognormal(np.log(45), 0.6, customers)
    z = (np.log(delay) - np.log(45)) / 0.6
    rate = rng.gamma(1.2, 1.0, customers) * np.exp(-delay_effect * z)
    # Routers have longer delays and return more often. That is not caused by the network, and the
    # analysis must not say it is.
    router = rng.random(customers) < 0.15
    delay = np.where(router, delay * 1.8, delay)
    count = 1 + rng.poisson(np.where(router, rate + 2.5, rate))
    owner = np.repeat(np.arange(customers), count)
    n = len(owner)

    start = pd.Timestamp("2019-04-01") + pd.to_timedelta(rng.uniform(0, 28 * 86400, n), unit="s")
    seconds = rng.lognormal(np.log(40_000), 0.8, n)
    seconds[rng.random(n) < 0.2] = 86_399  # many real sessions are cut off at one day
    end = start + pd.to_timedelta(seconds, unit="s")

    maker = rng.choice(["Maker A", "Maker B", "Maker C"], customers, p=[0.5, 0.3, 0.2])
    model = rng.integers(1, 5, customers)
    frame = pd.DataFrame(
        {
            "start": start.strftime("%m/%d/%Y %H:%M"),
            "start_ms": start.second * 1000 + start.microsecond // 1000,
            "end": end.strftime("%m/%d/%Y %H:%M"),
            "end_ms": end.second * 1000 + end.microsecond // 1000,
            "dur_ms_column": np.round(seconds),
            "dur_ms_1_column": np.round(seconds * 1000),
            "phone": 33_600_000_000.0 + owner,
            "rtt_dl": np.round(delay[owner] * rng.lognormal(0, 0.3, n)) + 1,
            "rtt_ul": np.round(rng.lognormal(np.log(5), 1, n)),
            "speed_dl": np.round(rng.lognormal(np.log(400), 2, n)),
            "speed_ul": np.round(rng.lognormal(np.log(60), 1, n)),
            "resent_dl": np.round(rng.lognormal(np.log(5e5), 3, n)).clip(max=2**32 - 1),
            "resent_ul": np.round(rng.lognormal(np.log(2e4), 2, n)),
            "maker": maker[owner],
            "handset": [
                f"{maker[i]} {'Router' if router[i] else 'model'} {model[i]}" for i in owner
            ],
        }
    )
    for app in APPS:
        for way, top in zip(("dl", "ul"), _MAX_BYTES[app], strict=True):
            values = (
                rng.uniform(0, top, n) if generated_apps else rng.lognormal(np.log(top / 20), 1, n)
            )
            frame[f"{app}_{way}"] = np.round(values)
    # The real download total leaves out "Other"; the upload total does not
    frame["total_dl"] = frame[[f"{app}_dl" for app in APPS if app != "other"]].sum(axis=1)
    frame["total_ul"] = frame[[f"{app}_ul" for app in APPS]].sum(axis=1)

    for column, share in {"rtt_dl": 0.19, "resent_dl": 0.59, "phone": 0.007}.items():
        frame.loc[rng.random(n) < share, column] = np.nan
    unknown = rng.random(n) < 0.03
    frame.loc[unknown, ["maker", "handset"]] = "undefined"
    frame.loc[rng.integers(0, n, 5), "phone"] = 882_397_000_000_000.0  # machine SIM cards

    empty = pd.DataFrame([dict.fromkeys(frame.columns)])
    frame = pd.concat(
        [frame, frame.iloc[:3], empty.astype(frame.dtypes.to_dict(), errors="ignore")]
    )
    raw = frame.rename(columns=_SOURCE).reset_index(drop=True)
    raw[SYNTHETIC_MARKER] = True
    return raw
