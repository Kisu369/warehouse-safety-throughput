"""
Load data/raw/*.csv into SQLite, build the analysis view, run every query in sql/
and write each result to data/processed/<query_name>.csv

Usage:  python scripts/run_sql.py
"""
import math
import sqlite3
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW, OUT, SQL = ROOT / "data" / "raw", ROOT / "data" / "processed", ROOT / "sql"
DB = ROOT / "data" / "warehouse.db"

LOAD_ORDER = ["sites", "interventions", "workers", "shifts", "downtime_events", "incidents"]


def connect() -> sqlite3.Connection:
    con = sqlite3.connect(DB)
    # Not every SQLite build ships math functions; register them so the SQL is portable.
    con.create_function("LN", 1, math.log)
    con.create_function("EXP", 1, math.exp)
    return con


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    DB.unlink(missing_ok=True)
    con = connect()
    con.executescript((SQL / "00_schema.sql").read_text())
    for t in LOAD_ORDER:
        pd.read_csv(RAW / f"{t}.csv").to_sql(t, con, if_exists="append", index=False)
    con.executescript((SQL / "01_view_shift_kpis.sql").read_text())

    for f in sorted(SQL.glob("0[2-9]_*.sql")):
        df = pd.read_sql_query(f.read_text(), con)
        name = f.stem[3:]
        df.to_csv(OUT / f"{name}.csv", index=False)
        print(f"\n== {f.name} ({len(df)} rows)")
        print(df.head(12).to_string(index=False))
    con.close()


if __name__ == "__main__":
    main()
