"""Command line: tellco run | demo | predict | break-even."""

import argparse
import logging
import os
import sys
from pathlib import Path

import pandas as pd

from tellco.config import load_config
from tellco.load import read_database, read_file
from tellco.pipeline import run
from tellco.repeat_use import predict
from tellco.synthetic import make_sessions
from tellco.valuation import Assumptions, base_value, break_even_margin


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="tellco", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)

    real = commands.add_parser("run", help="analyse the TellCo data")
    source = real.add_mutually_exclusive_group(required=True)
    source.add_argument("file", nargs="?", type=Path, help="CSV or Excel file")
    source.add_argument("--database", action="store_true", help="read from DATABASE_URL")
    real.add_argument("--table", default="xdr_data")
    real.add_argument("--output", type=Path, default=Path("outputs/tellco"))
    real.add_argument("--config", type=Path)
    real.add_argument("--save-to", metavar="URL", help="database for the scores (default: SQLite)")

    demo = commands.add_parser("demo", help="run everything on made-up data")
    demo.add_argument("--output", type=Path, default=Path("outputs/demo"))
    demo.add_argument("--customers", type=int, default=3000)

    chance = commands.add_parser("predict", help="chance that customers in a CSV file return")
    chance.add_argument("model", type=Path)
    chance.add_argument("customers", type=Path)

    price = commands.add_parser("break-even", help="margin per customer that repays a price")
    price.add_argument("--price", type=float, required=True)
    price.add_argument("--customers", type=int, required=True)
    price.add_argument("--monthly-churn", type=float, required=True, help="0.02 means 2%%")
    price.add_argument("--discount-rate", type=float, required=True, help="yearly; 0.1 means 10%%")
    price.add_argument("--years", type=int, default=5)
    price.add_argument("--monthly-margin", type=float, help="also value the customers at this")
    return parser


def _run(args: argparse.Namespace) -> None:
    if args.database:
        url = os.environ.get("DATABASE_URL")
        if not url:
            raise ValueError("Set DATABASE_URL to read from a database (see .env.example)")
        raw = read_database(url, args.table)
    else:
        raw = read_file(args.file)
    salt = os.environ.get("TELLCO_ID_SALT")
    run(raw, args.output, load_config(args.config), salt, args.save_to)
    print(f"Done. Open {args.output / 'findings.md'}")


def _demo(args: argparse.Namespace) -> None:
    args.output.mkdir(parents=True, exist_ok=True)
    path = args.output / "made_up_sessions.csv"
    make_sessions(args.customers).to_csv(path, index=False)
    run(read_file(path), args.output, load_config(None), salt="demo")
    print(f"Done. These results are from made-up data. Open {args.output / 'findings.md'}")


def _predict(args: argparse.Namespace) -> None:
    customers = pd.read_csv(args.customers)
    print(
        customers.assign(chance_of_return=predict(args.model, customers).round(4)).to_csv(
            index=False
        )
    )


def _break_even(args: argparse.Namespace) -> None:
    assumptions = Assumptions(args.customers, args.monthly_churn, args.discount_rate, args.years)
    margin = break_even_margin(assumptions, args.price)
    print(f"Each customer must bring in {margin:,.2f} a month to repay the price.")
    if args.monthly_margin is not None:
        value = base_value(assumptions, args.monthly_margin)
        print(f"At {args.monthly_margin:,.2f} a month, today's customers are worth {value:,.0f}.")
    print("This uses only your assumptions. The TellCo data has no financial figures.")


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    args = _parser().parse_args(argv)
    handler = {"run": _run, "demo": _demo, "predict": _predict, "break-even": _break_even}[
        args.command
    ]
    try:
        handler(args)
    except (ValueError, FileNotFoundError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
