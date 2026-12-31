"""Read the raw sessions from a file or a database and check their structure.

SIM, device and session identifiers are never loaded: the analysis does not need them.
"""

import logging
from pathlib import Path

import pandas as pd
from sqlalchemy import create_engine, inspect, text

from tellco.schema import NUMBER_COLUMNS, SOURCE_COLUMNS, SYNTHETIC_MARKER

log = logging.getLogger(__name__)


class SchemaError(ValueError):
    """The source does not have the structure the analysis needs."""


def read_file(path: Path) -> pd.DataFrame:
    if not path.exists():
        raise FileNotFoundError(
            f"{path} does not exist. See data/README.md for how to get the data."
        )

    def wanted(name: object) -> bool:
        return name in SOURCE_COLUMNS or name == SYNTHETIC_MARKER

    if path.suffix.lower() in {".xlsx", ".xls"}:
        raw = pd.read_excel(path, usecols=wanted)
    elif path.suffix.lower() in {".csv", ".gz", ".zip"}:
        raw = pd.read_csv(path, usecols=wanted, low_memory=False)
    else:
        raise ValueError(
            f"Cannot read {path.suffix or 'a file with no extension'}: use CSV or Excel"
        )
    return standardise(raw)


def read_database(url: str, table: str = "xdr_data") -> pd.DataFrame:
    engine = create_engine(url)
    try:
        if not inspect(engine).has_table(table):
            raise SchemaError(f"The database has no table called {table}")
        present = {column["name"] for column in inspect(engine).get_columns(table)}
        columns = [name for name in [*SOURCE_COLUMNS, SYNTHETIC_MARKER] if name in present]
        if not columns:
            raise SchemaError(f"Table {table} has none of the expected columns")
        quote = engine.dialect.identifier_preparer.quote
        # Names with "%" or ":" would be read as query parameters, but none of SOURCE_COLUMNS do.
        query = f"SELECT {', '.join(map(quote, columns))} FROM {quote(table)}"
        with engine.connect() as connection:
            return standardise(pd.read_sql(text(query), connection))
    finally:
        engine.dispose()


def standardise(raw: pd.DataFrame) -> pd.DataFrame:
    """Check that every column is there and numeric where it should be, then rename them."""
    missing = [name for name in SOURCE_COLUMNS if name not in raw.columns]
    if missing:
        raise SchemaError(f"Missing columns: {', '.join(missing)}")
    if raw.empty:
        raise SchemaError("The source has no rows")

    frame = raw[list(SOURCE_COLUMNS)].rename(columns=SOURCE_COLUMNS)
    for source, name in NUMBER_COLUMNS.items():
        numbers = pd.to_numeric(frame[name], errors="coerce")
        broken = int((numbers.isna() & frame[name].notna()).sum())
        if broken:
            raise SchemaError(f"{source} has {broken} values that are not numbers")
        frame[name] = numbers.astype("float64")
    frame.attrs["synthetic"] = SYNTHETIC_MARKER in raw.columns
    log.info("Loaded %s sessions", f"{len(frame):,}")
    return frame
