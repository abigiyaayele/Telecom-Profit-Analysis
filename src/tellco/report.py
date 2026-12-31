"""Write the findings page from the results of a run."""

from typing import Any

import pandas as pd

from tellco.repeat_use import RepeatUse, SlowPhones

SMALL_GAIN = 0.01  # a change in AUC below this has little practical use

WARNING = (
    "> **This page describes made-up demo data.** It shows what a run produces. "
    "It says nothing about TellCo.\n"
)


HEADINGS = {
    "shortest": "shortest delay (ms)",
    "longest": "longest delay (ms)",
    "rtt_dl": "delay (ms)",
    "speed_dl": "speed (kbps)",
    "auc": "AUC",
    "brier": "Brier score",
}


def _table(frame: pd.DataFrame, formats: dict[str, str]) -> str:
    def cell(name: str, value: object) -> str:
        if value is None or pd.isna(value):
            return "not measured"
        return formats[name].format(value) if name in formats else str(value)

    header = "| " + " | ".join(HEADINGS.get(name, name.replace("_", " ")) for name in frame) + " |"
    rule = "|" + " --- |" * len(frame.columns)
    rows = [
        "| " + " | ".join(cell(name, row[name]) for name in frame.columns) + " |"
        for row in frame.to_dict("records")
    ]
    return "\n".join([header, rule, *rows])


def _repeat_use_text(result: RepeatUse) -> str:
    low, high = result.network_gain_low, result.network_gain_high
    if low > -SMALL_GAIN and high < SMALL_GAIN:
        verdict = "Adding network quality makes no practical difference to the overall prediction."
    elif low > 0:
        verdict = "Adding network quality improves the prediction of who comes back."
    elif high < 0:
        verdict = "Adding network quality made the prediction worse."
    else:
        verdict = "It is not clear whether network quality improves the overall prediction."
    return (
        f"{result.customers:,} customers had finished a session by {result.split:%d %B %Y}, and "
        f"{result.return_rate:.1%} of them started another one later. {verdict} Once past "
        f"usage and the kind of device are known, it changes the AUC by {result.network_gain:+.3f} "
        f"(95% range {low:+.3f} to {high:+.3f}).\n\n"
        + _table(result.by_device, {"customers": "{:,}", "came_back": "{:.1%}"})
        + "\n\n"
        + _table(result.scores, {"auc": "{:.3f}", "average_precision": "{:.3f}", "brier": "{:.4f}"})
        + _slow_phones_text(result.slow_phones)
        + "\n\nThis is an association. It does not prove that the network causes customers to stay "
        "or leave, and a few days are too short to call it churn."
    )


def _slow_phones_text(slow: SlowPhones | None) -> str:
    if slow is None:
        return ""
    if slow.high < 1:
        verdict = "**The worst-served phone customers came back less often.**"
    elif slow.low > 1:
        verdict = "**The phone customers with the longest delays came back more often.**"
    else:
        verdict = "The phone customers with the longest delays show no clear difference."
    formats = {
        "customers": "{:,}",
        "shortest": "{:,.0f}",
        "longest": "{:,.0f}",
        "came_back": "{:.1%}",
    }
    table = slow.table.rename(columns={"fifth": "phones by delay, fifth"})
    return (
        f"\n\n{verdict} Against customers with similar time connected, days since the last session "
        f"and number of sessions, the slowest fifth had {slow.odds_ratio:.2f} times the odds of "
        f"returning (95% range {slow.low:.2f} to {slow.high:.2f}). This comparison is "
        "exploratory, so confirm it on another period before acting on it.\n\n"
        + _table(table, formats)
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
        "There were too few customers per phone model to test for differences."
        if delay is None
        else f"Among the most common phones, the model explains {delay:.1%} of the variation in "
        "delay rankings."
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
        "## Which devices do customers use?",
        "Routers include hotspots and modems. The maker and model tables cover phones only.",
        _table(
            results["devices"],
            share
            | count
            | {"sessions": "{:.1f}", "hours": "{:,.1f}", "rtt_dl": "{:.0f}", "speed_dl": "{:,.0f}"},
        ),
        _table(results["makers"], share | count),
        "![Phone makers](figures/makers.png)",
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
        "Customers are split at the median activity and the median delay for their kind of device, "
        "so the four groups are relative. Activity combines sessions and time connected.",
        _table(
            results["segments"],
            share
            | count
            | {"sessions": "{:.1f}", "hours": "{:,.1f}", "rtt_dl": "{:.0f}", "routers": "{:.1%}"},
        ),
        "![Segments](figures/segments.png)",
        "## Does the network differ between phones?",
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
