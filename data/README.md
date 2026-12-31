# Data

The TellCo file is **not** in this repository. It was handed out in 10 Academy's week 2 challenge, and it
holds phone numbers (MSISDN), SIM numbers (IMSI) and device numbers (IMEI). Git ignores everything in this
folder except this page.

Save your copy here, for example as `data/tellco.csv`. The loader needs the original column names, such as
`MSISDN/Number`, `Dur. (ms)` and `Youtube DL (Bytes)`. CSV, Excel and a PostgreSQL table all work.

The published results use a 55 MB CSV of 150,001 rows and 55 columns. To check that your copy is the same:

```bash
sha256sum data/tellco.csv
# 0e0c7d2ddfd126bf02b0b30689badbcb50ceae8dcb5b50f92eb0a38cc19182d4
```

Without the file, `make demo` runs the whole workflow on made-up data.
