# Data audit

The results come from the full challenge file. It is the same data the May 2024 notebooks used: the row count, the
customer count and the app statistics all match what those notebooks printed. The printed values are kept in
[`reports/original_run_statistics.json`](../reports/original_run_statistics.json), and a test compares them with the
new results. The notebooks are in the git history (commit `adf4c6b`).

## The app volumes look randomly generated

![Quartiles of the app volumes](../reports/tellco/figures/app_spread.png)

Real data use has a long tail: most sessions are small and a few are huge. In TellCo's file, volumes are spread
evenly from zero to a fixed maximum. In all 14 columns, the quartiles sit at almost exactly 25%, 50% and 75% of
the maximum, as they do for random numbers.

The totals are uncorrelated too: download against upload -0.002, and duration against download 0.001. In real
sessions you would expect longer ones to carry more traffic.

So rankings of apps, "top users by traffic" and groups built on traffic do not describe customer behaviour.

## Other faults

| Fault | Evidence |
| --- | --- |
| The download total leaves out "Other" | It equals the sum of the other six apps in 100% of sessions |
| Home routers are counted as handsets | The most common device, the Huawei B528S-23A, is a 4G home router |
| The file covers one week | Every session ended between 24 and 30 April 2019. Sessions that began earlier are there only if they were very long |
| "Dur. (ms)" is in seconds | The first session lasts 21 days; the column says 1,823,652 |
| Delay is missing in 18.6% of sessions, resent data in 58.8% | The original filled delay with the average, 110 ms, against a median of 45 ms |
| Not every number is a person | The largest "phone number" has 15 digits and belongs to a Quectel modem |
| Resent volume reaches 4.29 GB | This is the most a 32-bit counter can hold, so larger values may be cut off or wrap around |
| Most customers have one or two sessions | 148,935 sessions from 106,856 customers |
| Many sessions stop at 24 hours | The median is 86,399 seconds, one second short of a day, so length partly reflects a network limit |

## What the original analysis got wrong

- **"Top 3 applications"** compared only Social Media, Google and Email.
- **"Duration deciles"** had nine groups, one of them double-sized, because equal durations were merged. They also
  grouped sessions, not customers.
- **Satisfaction scores, the regression and the database export** were described in the README but never written.
- **The investment question** had no answer. The file has no revenue, prices or costs.

## A result that did not survive

The first run on the real file suggested that network quality clearly helps to predict who comes back: it raised
the AUC by 0.033. That was mostly the routers. They have longer delays, higher speeds and far more repeat sessions
than phones. Once the model knows the kind of device, the gain falls to 0.001 (95% range -0.000 to +0.002).

One narrower pattern remains. The slowest fifth of phone customers, with delays of 97 ms or more, came back less
often than customers with similar usage (odds ratio 0.58, 95% range 0.51 to 0.67). Moving the split date gives the
same direction: 0.53 with 35% of sessions before the split, and 0.79 with 65%. The size is uncertain, and the
pattern was found by exploring this file.

## Method changes

| Planned in 2024 | Now | Why |
| --- | --- | --- |
| Score is the distance from the worst cluster | Average percentile rank, 0 to 100 | Distance also rises for customers who are worse than that cluster |
| Three clusters, fixed | Chosen by silhouette and by repeatability on random halves | Three was never tested |
| Predict the satisfaction score with regression | Predict who comes back in the second half of the period | The score is calculated from the same inputs, so predicting it proves nothing |
| Experience uses delay, speed and resent data | Delay only, ranked within the kind of device | Among phones, speed falls as time connected rises and is higher where delay is longer, so it does not measure quality |
| Average per customer | Median per customer | Single sessions report delays of up to 97 seconds |
