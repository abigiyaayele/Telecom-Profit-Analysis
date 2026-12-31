"""Save the customer scores to a SQL database."""

import pandas as pd
from sqlalchemy import create_engine


def save_scores(scores: pd.DataFrame, url: str, table: str = "customer_scores") -> int:
    """Replace the table in one transaction, so readers never see half of it."""
    engine = create_engine(url)
    try:
        with engine.begin() as connection:
            scores.rename_axis("customer").reset_index().to_sql(
                table, connection, if_exists="replace", index=False, chunksize=5000
            )
    finally:
        engine.dispose()
    return len(scores)
