"""Write the findings page from the results of a run."""

from typing import Any

import pandas as pd

from tellco.repeat_use import RepeatUse

WARNING = (
    "> **This page describes made-up demo data.** It shows what a run produces. "
    "It says nothing about TellCo.\n"
)


def _table(frame: pd.DataFrame, formats: dict[str, str]) -> str:
    def cell(name: str, value: object) -> str:
        if value is None or pd.isna(value):
            return "not measured"
        return formats[name].format(value) if name in formats else str(value)

    header = "| " + " | ".join(str(name).replace("_", " ") for name in frame.columns) + " |"
    rule = "|" + " --- |" * len(frame.columns)
    rows = [
        "| " + " | ".join(cell(name, row[name]) for name in frame.columns) + " |"
        for row in frame.to_dict("records")
    ]
    return "\n".join([header, rule, *rows])


def _repeat_use_text(result: RepeatUse) -> str:
    low, high = result.network_gain_low, result.network_gain_high
    if low > 0:
        verdict = "Network experience helps to tell who comes back, beyond what past usage shows."
    elif high < 0:
        verdict = "Adding network experience made the prediction worse."
    else:
        verdict = "Network experience adds no clear information beyond past usage."
    return (
        f"{result.customers:,} customers had finished a session by {result.split:%d %B %Y}, and "
        f"{result.return_rate:.1%} of them started another one later. {verdict} The change in "
        f"AUC is {result.network_gain:+.3f} (95% range {low:+.3f} to {high:+.3f}).\n\n"
        + _table(result.scores, {"auc": "{:.3f}", "average_precision": "{:.3f}", "brier": "{:.4f}"})
        + "\n\nThis is an association. It does not prove that the network causes customers to stay "
        "or leave, and one month is too short to call it churn."
    )


def write_findings(results: dict[str, Any], synthetic: bool) -> str:
    quality = results["quality"]
    clustering = results["engagement_groups"]
    checks = pd.DataFrame(
        [
            {
                "check": check.name,
                "result": "Problem" if check.problem else "OK",
                "finding": check.finding,
                "what the analysis does": check.action,
            }
            for check in quality.checks
        ]
    )
    share, count = {"share": "{:.1%}"}, {"customers": "{:,}"}
    apps = results["apps"].assign(gigabytes=results["apps"]["bytes"] / 1e9).drop(columns="bytes")
    apps_note = (
        "These volumes are described for completeness only. They look randomly generated, so they "
        "do not show which apps customers prefer."
        if not quality.app_volumes_usable
        else "Traffic in both directions, all sessions."
    )
    group_note = (
        ""
        if clustering.stable
        else (
            " No choice repeated reliably on random halves of the customers, so treat these groups "
            "with caution."
        )
    )
    delay = results["handset_tests"].set_index("metric")["effect_size"].get("rtt_dl")
    delay_note = (
        "There were too few customers per handset to test for differences."
        if delay is None
        else f"The handset explains {delay:.1%} of the variation in delay rankings."
    )
    dropped = ", ".join(f"{n:,} {reason}" for reason, n in results["dropped"].items() if n)
    sections = [
        "# Findings",
        WARNING if synthetic else "",
        f"{results['sessions']:,} sessions from {results['customer_count']:,} customers, "
        f"{results['first_day']:%d %B %Y} to {results['last_day']:%d %B %Y}. "
        f"Rows left out: {dropped or 'none'}.",
        "## Can the data be trusted?",
        _table(checks, {}),
        "![App volumes](figures/app_spread.png)",
        "## Which handsets do customers use?",
        _table(results["makers"], share | count),
        "![Handset makers](figures/makers.png)",
        _table(results["handsets_by_maker"], share | count),
        "## Which apps carry the traffic?",
        apps_note,
        _table(apps, share | {"gigabytes": "{:,.1f}"}),
        "## How engaged are customers?",
        f"Customers fall into {clustering.k} groups.{group_note}",
        _table(
            results["engagement_profile"],
            share
            | count
            | {"median_sessions": "{:.0f}", "median_hours": "{:,.1f}", "median_traffic": "{:,.0f}"},
        ),
        "## Who should the network team look at first?",
        "Customers are split at the median engagement and network experience score, so the four "
        'groups are relative. The "satisfaction proxy" averages the two scores. Nobody was asked '
        "how satisfied they are.",
        _table(
            results["segments"],
            share
            | count
            | {"sessions": "{:.1f}", "hours": "{:,.1f}", "rtt_dl": "{:.0f}", "speed_dl": "{:,.0f}"},
        ),
        "![Segments](figures/segments.png)",
        "## Does the network differ between handsets?",
        delay_note,
        "![Handset delay](figures/handset_delay.png)" if delay is not None else "",
        "## Do customers with a better network come back?",
        _repeat_use_text(results["repeat_use"])
        if results["repeat_use"]
        else f"Not analysed: {results['repeat_use_error']}.",
        "![Repeat use models](figures/repeat_use.png)" if results["repeat_use"] else "",
        "## Is TellCo worth buying?",
        "This data cannot answer that. It has no revenue, prices or costs. Use "
        "`tellco break-even` to see what each customer would have to earn at a given price.",
    ]
    return "\n\n".join(part.rstrip() for part in sections if part) + "\n"
