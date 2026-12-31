"""Names of the source columns and the shorter names used in the code."""

APPS = ("social_media", "google", "email", "youtube", "netflix", "gaming", "other")

_APP_SOURCE_NAMES = {
    "social_media": "Social Media",
    "google": "Google",
    "email": "Email",
    "youtube": "Youtube",
    "netflix": "Netflix",
    "gaming": "Gaming",
    "other": "Other",
}

APP_DL = [f"{app}_dl" for app in APPS]
APP_UL = [f"{app}_ul" for app in APPS]

TEXT_COLUMNS = {
    "Start": "start",
    "End": "end",
    "Handset Manufacturer": "maker",
    "Handset Type": "handset",
}

NUMBER_COLUMNS = {
    "Start ms": "start_ms",
    "End ms": "end_ms",
    "Dur. (ms)": "dur_ms_column",
    "Dur. (ms).1": "dur_ms_1_column",
    "MSISDN/Number": "phone",
    "Avg RTT DL (ms)": "rtt_dl",
    "Avg RTT UL (ms)": "rtt_ul",
    "Avg Bearer TP DL (kbps)": "speed_dl",
    "Avg Bearer TP UL (kbps)": "speed_ul",
    "TCP DL Retrans. Vol (Bytes)": "resent_dl",
    "TCP UL Retrans. Vol (Bytes)": "resent_ul",
    **{
        f"{_APP_SOURCE_NAMES[app]} {way} (Bytes)": f"{app}_{way.lower()}"
        for app in APPS
        for way in ("DL", "UL")
    },
    "Total DL (Bytes)": "total_dl",
    "Total UL (Bytes)": "total_ul",
}

SOURCE_COLUMNS = {**TEXT_COLUMNS, **NUMBER_COLUMNS}

# Added by the generator in synthetic.py, so made-up data is recognised wherever it is loaded from.
SYNTHETIC_MARKER = "Synthetic"
