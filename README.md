# TellCo customer and network analysis

TellCo is a mobile operator that is up for sale. This project checks what its network records can and cannot tell
an investor: who the customers are, how active they are, how well the network serves them, and whether poor
service goes with customers not coming back.

> **Status:** the TellCo file is not public and is not in this repository. The code is tested on made-up data with
> the same structure and faults. The only findings about TellCo below come from statistics saved when the original
> notebooks ran on the full file in May 2024.

## What we know about TellCo

**The app traffic looks randomly generated.** In all seven app columns with saved statistics, volumes are spread
evenly from zero to a maximum. Real usage has many small sessions and a few huge ones. App rankings and "heaviest
users" from this file therefore mean nothing.

![Quartiles of TellCo app volumes against random numbers](reports/figures/original_app_spread.png)

**The file cannot say whether TellCo is worth buying.** It has no revenue, prices or costs. It covers about 150,000
sessions from 106,856 customers, mostly in April 2019.

**Other faults change the results if you miss them.** The download total leaves out one app category, a column
labelled milliseconds holds seconds, and some "customers" are modems. The [data audit](docs/data_audit.md) has the
evidence.

**Recommendation to an investor:** do not price TellCo on this file. Ask for billing data (revenue and margin per
customer), at least 12 months of activity to measure churn, and an explanation of how the app volumes were made.

## Questions and methods

| Question | For | Method |
| --- | --- | --- |
| Can the data be trusted? | Investor | Seven automatic checks, each with a stated consequence |
| Which handsets do customers use? | Marketing | Each customer's main handset, counted per person |
| How engaged are customers? | Marketing | K-means groups, chosen by quality and repeatability |
| Who should the network team help first? | Network team | Engagement and experience scores, split into four segments |
| Does the network differ by handset? | Network team | Medians with 95% ranges, Kruskal-Wallis test and effect size |
| Do better-served customers come back? | Investor | Past usage predicts later sessions, with and without network data |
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
make dashboard   # http://localhost:8501
```

With the TellCo file ([how to prepare it](data/README.md)):

```bash
make pipeline DATA=data/tellco.csv        # results in outputs/tellco
```

To read from PostgreSQL, set `DATABASE_URL` as shown in [.env.example](.env.example):

```bash
export DATABASE_URL=postgresql+psycopg://USER:PASSWORD@localhost:5432/DBNAME
.venv/bin/tellco run --database --table xdr_data
```

Set `TELLCO_ID_SALT` too if customer codes must stay the same between runs. Settings are in
[configs/default.yaml](configs/default.yaml); pass your own copy with `--config`.

With Docker, which shows the demo:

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
sessions,hours,days_since_last,rtt_dl,speed_dl,resent_dl
5,80,1,30,900,
1,2,12,,40,
$ .venv/bin/tellco predict outputs/demo/customers/repeat_use.joblib people.csv
sessions,hours,days_since_last,rtt_dl,speed_dl,resent_dl,chance_of_return
5,80,1,30.0,900,,0.7923
1,2,12,,40,,0.4751
```

![Dashboard showing made-up demo data](reports/figures/dashboard_demo.png)

## Tests

```bash
make lint
make test
```

The 64 tests cover loading, cleaning, each quality check, scoring, the model, the report, the dashboard and the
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
reports/             saved statistics from the original run, and charts
src/tellco/          loading, checks, cleaning, analysis, report and command line
tests/
```

## Limitations

- The full analysis has not been run on the TellCo file since the rebuild.
- About a month of data can show repeat use, not churn or growth.
- The satisfaction score is a proxy built from usage and network quality. No customer was asked.
- Low speed can mean a poor network or a customer who needed little data.
- Links between the network and repeat use are associations, not proof of cause.

**Next steps:** run the full file, then add billing data so that profit per segment can be measured.

## Author

Abigiya Ayele. The project began as 10 Academy's week 2 challenge.
