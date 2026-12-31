# TellCo customer and network analysis

TellCo is a mobile operator that is up for sale. This project checks what its network records can and cannot tell
an investor: who the customers are, how active they are, how well the network serves them, and whether poor
service goes with customers not coming back.

The analysis runs on the full challenge file: 150,000 sessions from 106,856 customer numbers. All results are in
[reports/tellco/findings.md](reports/tellco/findings.md).

## Key findings

1. **The app traffic looks randomly generated.** In all 14 app columns, volumes are spread evenly from zero to a
   maximum. Real usage has many small sessions and a few huge ones, so rankings of "top apps" and "heaviest users"
   from this file mean nothing.
2. **The most common device is a home router, not a phone.** Routers and hotspots are 11.7% of customers. They have
   longer delays than phones (72 ms against 41 ms) and came back four times as often (36% against 9%). Mixed
   together, they make the network look far more important than it is.
3. **The phone customers with the worst delays came back less often:** 4.4%, against 9 to 10% for all others. With
   similar usage, their odds of returning were 42% lower. Delay below about 100 ms made no visible difference. This
   is an association from a few days of data, not proof of cause.
4. **The file covers one week, not a month.** Every session ended between 24 and 30 April 2019. It cannot show
   growth or churn.
5. **It cannot say whether TellCo is worth buying.** It has no revenue, prices or costs.

![Quartiles of TellCo app volumes against random numbers](reports/tellco/figures/app_spread.png)

## Recommendations

- **Investor:** do not price TellCo on this file. Ask for revenue and margin per customer, at least 12 months of
  activity, and an explanation of how the app volumes were made.
- **Network team:** start with phone customers whose delay is above about 100 ms, and check on a second period
  whether they really leave more often.
- **Marketing:** treat router and phone customers as separate segments. Apple and Samsung make 84% of the phones.

## Questions and methods

| Question | For | Method |
| --- | --- | --- |
| Can the data be trusted? | Investor | Eight automatic checks, each with a stated consequence |
| Which devices do customers use? | Marketing | Each customer's main device, with routers kept apart from phones |
| How engaged are customers? | Marketing | K-means groups, chosen by quality and repeatability |
| Who should the network team help first? | Network team | Activity and delay, compared with customers on the same kind of device |
| Does the network differ by phone model? | Network team | Medians with 95% ranges, Kruskal-Wallis test and effect size |
| Do better-served customers come back? | Investor | Predict later sessions with and without network data, then compare the slowest fifth of phones |
| What must be true to justify a price? | Investor | Break-even calculator using only the investor's assumptions |

Success means every step runs from one command, faults are found before analysis, and no result claims more than
the data supports.

## How it works

```mermaid
flowchart LR
    A[CSV, Excel or PostgreSQL] --> B[Check columns and types]
    B --> C[Data quality checks]
    B --> D[Clean and scramble customer numbers]
    C -->|app volumes usable?| E
    D --> E[One row per customer]
    E --> F[Groups, scores and segments]
    D --> G[Repeat-use model]
    F --> H[Report, charts and dashboard]
    G --> H
    F --> I[(SQL database)]
```

- **Privacy:** SIM and device numbers are never loaded. Phone numbers are replaced with codes that need a secret to
  recreate. Shared results hold totals only.
- **App traffic is scored only if it passes the check.** Otherwise engagement uses sessions and connected time.
- **Delay is the only network score.** Average speed and resent data mostly show how much a customer downloads.
- **No leakage:** the repeat-use model sees only sessions that ended before the split date. Every customer is
  scored by a model that was not trained on them.
- **Made-up data stays labelled** in the data, the charts, the report and the dashboard.

## Run it

You need Python 3.12 or 3.13 and `make`.

```bash
git clone https://github.com/abigiyaayele/Telecom-Profit-Analysis.git
cd Telecom-Profit-Analysis
make setup
make demo        # whole workflow on made-up data, results in outputs/demo
make dashboard   # published TellCo results on http://localhost:8501
```

With the TellCo file ([how to prepare it](data/README.md)):

```bash
make pipeline DATA=data/tellco.csv        # results in outputs/tellco
```

To see your own results instead, start the dashboard after `make pipeline`, or set `TELLCO_RESULTS` to a results
folder such as `outputs/demo`.

To read from PostgreSQL, set `DATABASE_URL` as shown in [.env.example](.env.example):

```bash
export DATABASE_URL=postgresql+psycopg://USER:PASSWORD@localhost:5432/DBNAME
.venv/bin/tellco run --database --table xdr_data
```

Set `TELLCO_ID_SALT` too if customer codes must stay the same between runs. Settings are in
[configs/default.yaml](configs/default.yaml); pass your own copy with `--config`.

With Docker:

```bash
docker build -t tellco .
docker run -p 8501:8501 tellco
```

### Examples

What must each customer earn? These inputs are examples, not TellCo figures.

```console
$ .venv/bin/tellco break-even --price 10000000 --customers 100000 --monthly-churn 0.02 --discount-rate 0.1
Each customer must bring in 3.50 a month to repay the price.
This uses only your assumptions. The TellCo data has no financial figures.
```

How likely are two customers to return? This uses the demo model.

```console
$ cat people.csv
sessions,hours,days_since_last,is_router,rtt_dl,speed_dl,resent_dl
5,80,1,1,30,900,
1,2,12,0,,40,
$ .venv/bin/tellco predict outputs/demo/customers/repeat_use.joblib people.csv
sessions,hours,days_since_last,is_router,rtt_dl,speed_dl,resent_dl,chance_of_return
5,80,1,1,30.0,900,,0.9687
1,2,12,0,,40,,0.4779
```

![Dashboard with the TellCo results](reports/figures/dashboard.png)

## Tests

```bash
make lint
make test
```

The 70 tests cover loading, cleaning, each quality check, scoring, the model, the report, the dashboard and the
command line. Some plant a known effect and check that it is found; one checks that no effect is reported when there
is none. The PostgreSQL test needs `TEST_DATABASE_URL` and is skipped without it. GitHub Actions runs everything on
each pull request with Python 3.12 and 3.13, including PostgreSQL and the Docker image.

## Tools

pandas and SciPy for the analysis, scikit-learn for groups and models, SQLAlchemy for PostgreSQL and SQLite,
Streamlit and Plotly for the dashboard, Matplotlib for charts, and pytest, Ruff, mypy and GitHub Actions for quality.
There is no model server or experiment tracker, because one small model does not need them.

## Project structure

```
app/dashboard.py     interactive results and price calculator
configs/             settings
data/                your copy of the file (ignored by git)
docs/data_audit.md   evidence about the original data and method changes
reports/tellco/      findings, charts and tables from the TellCo file (totals only)
reports/             statistics saved in the 2024 notebooks, and a dashboard image
src/tellco/          loading, checks, cleaning, analysis, report and command line
tests/
```

## Limitations

- One week of data can show repeat use, not churn or growth.
- The file seems cut in two ways: by end date, and at 150,000 rows. Customers who returned late may be missed.
- The slow-phone result was found by exploring this file. It needs a second period to confirm it.
- The satisfaction score is a proxy built from usage and network quality. No customer was asked.
- Links between the network and repeat use are associations, not proof of cause.

**Next steps:** repeat the analysis on another period, and add billing data so that profit per segment can be measured.

## Author

Abigiya Ayele. The project began as 10 Academy's week 2 challenge.
