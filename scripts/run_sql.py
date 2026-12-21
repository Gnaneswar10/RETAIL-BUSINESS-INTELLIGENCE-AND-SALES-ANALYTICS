"""Load the cleaned data into SQLite and run every business query in sql/, saving results to reports/sql_results/."""
import sqlite3

import pandas as pd

from scripts.config import CLEAN_PARQUET, SQL_DIR, SQL_RESULTS_DIR, SQLITE_DB


def build_db() -> sqlite3.Connection:
    df = pd.read_parquet(CLEAN_PARQUET)
    for col in ("invoice_ts", "invoice_date", "invoice_month"):
        fmt = "%Y-%m-%d %H:%M:%S" if col == "invoice_ts" else "%Y-%m-%d"
        df[col] = df[col].dt.strftime(fmt)
    SQLITE_DB.unlink(missing_ok=True)
    con = sqlite3.connect(SQLITE_DB)
    df.to_sql("sales", con, index=False, chunksize=50_000)
    con.executescript("""
        CREATE INDEX ix_sales_type ON sales(line_type);
        CREATE INDEX ix_sales_invoice ON sales(invoice);
        CREATE INDEX ix_sales_stock ON sales(stock_code);
        CREATE INDEX ix_sales_customer ON sales(customer_id);
    """)
    con.executescript((SQL_DIR / "00_schema_views.sql").read_text())
    return con


def run_queries(con: sqlite3.Connection) -> dict[str, pd.DataFrame]:
    SQL_RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    results = {}
    for path in sorted(SQL_DIR.glob("[0-9][0-9]_*.sql")):
        if path.name.startswith("00_"):
            continue
        df = pd.read_sql_query(path.read_text(), con)
        df.to_csv(SQL_RESULTS_DIR / f"{path.stem}.csv", index=False)
        results[path.stem] = df
        print(f"{path.stem}: {len(df)} rows")
    return results


if __name__ == "__main__":
    con = build_db()
    run_queries(con)
    con.close()
