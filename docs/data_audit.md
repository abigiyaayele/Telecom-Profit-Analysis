# What the original project shows about its data

The TellCo file is not in the repository, but the May 2024 notebooks printed statistics for the full file. They
are copied into [`reports/original_run_statistics.json`](../reports/original_run_statistics.json), and `make audit`
redraws the chart below from them. The notebooks themselves are in the git history (commit `adf4c6b`).

## The app volumes look randomly generated

![Quartiles of the app volumes](../reports/figures/original_app_spread.png)

Real data use has a long tail: most sessions are small and a few are huge. In TellCo's file, volumes are spread
evenly from zero to a fixed maximum. For all seven columns with saved statistics, the quartiles, mean and standard
deviation are within 0.21% of the maximum of what evenly spread random numbers give. YouTube and Netflix uploads
even share the same maximum.

The totals are uncorrelated too: download against upload -0.002, and duration against download 0.001. In real
sessions you would expect longer ones to carry more traffic.

So rankings of apps, "top users by traffic" and groups built on traffic do not describe customer behaviour.
The saved statistics cover 7 of the 14 app columns. The pipeline tests all 14 when it has the file.

## Other faults

| Fault | Evidence |
| --- | --- |
| The download total leaves out "Other" | In all five printed sessions, Gaming plus Other is larger than the total |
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

## Method changes

| Planned in 2024 | Now | Why |
| --- | --- | --- |
| Score is the distance from the worst cluster | Average percentile rank, 0 to 100 | Distance also rises for customers who are worse than that cluster |
| Three clusters, fixed | Chosen by silhouette and by repeatability on random halves | Three was never tested |
| Predict the satisfaction score with regression | Predict who comes back in the second half of the period | The score is calculated from the same inputs, so predicting it proves nothing |
| Average per customer | Median per customer | Single sessions report delays of up to 97 seconds |
