"""Run a read-only SQL query on the sales database."""
import os
import sqlite3
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv

from core.guardrails import check_sql

load_dotenv()
ROOT = Path(__file__).resolve().parents[1]
DB_PATH = ROOT / os.getenv("DB_PATH", "data/sales.db")


def _connect(db_path=None):
    path = Path(db_path or DB_PATH)
    if not path.exists():
        raise FileNotFoundError(f"Database not found: {path}. Run: python data/load_data.py")
    # mode=ro opens the database read-only, a second safety layer after check_sql
    return sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True)


def run_query(sql: str, limit: int = 500, db_path=None) -> pd.DataFrame:
    q = check_sql(sql)
    with _connect(db_path) as con:
        return pd.read_sql_query(f"SELECT * FROM ({q}) LIMIT {limit}", con)


def get_schema(db_path=None) -> str:
    """Table structure plus the allowed values of the main text columns, for the LLM prompt."""
    with _connect(db_path) as con:
        cols = con.execute("PRAGMA table_info(orders)").fetchall()
        lines = ["Table: orders", "Columns:"] + [f"  {c[1]} ({c[2] or 'TEXT'})" for c in cols]
        names = {c[1] for c in cols}
        for col in ("region", "category", "sub_category", "segment", "ship_mode"):
            if col in names:
                vals = [r[0] for r in con.execute(f"SELECT DISTINCT {col} FROM orders ORDER BY 1")]
                lines.append(f"  values of {col}: {', '.join(map(str, vals))}")
        if "order_date" in names:
            lo, hi = con.execute("SELECT MIN(order_date), MAX(order_date) FROM orders").fetchone()
            lines.append(f"  order_date range: {lo} to {hi} (text, format YYYY-MM-DD)")
    return "\n".join(lines)


def get_kpis(db_path=None) -> dict:
    with _connect(db_path) as con:
        s, p, o, c = con.execute(
            "SELECT SUM(sales), SUM(profit), COUNT(DISTINCT order_id), COUNT(DISTINCT customer_id) FROM orders"
        ).fetchone()
    return {"sales": s, "profit": p, "orders": o, "customers": c, "margin": (p / s * 100) if s else 0}


def ensure_db():
    """On a fresh machine / Streamlit Cloud: build sales.db from the cleaned CSV in powerbi/ if it is missing.
    (That CSV has no customer names, so it is safe to put on GitHub.)"""
    if DB_PATH.exists():
        return
    csv = ROOT / "powerbi" / "orders_for_powerbi.csv"
    if not csv.exists():
        raise FileNotFoundError("No database and no powerbi/orders_for_powerbi.csv. Run: python data/load_data.py")
    DB_PATH.parent.mkdir(exist_ok=True)
    with sqlite3.connect(DB_PATH) as con:
        pd.read_csv(csv).to_sql("orders", con, if_exists="replace", index=False)
