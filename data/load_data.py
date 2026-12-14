"""Load the Superstore CSV into SQLite and write the privacy-safe copy for Power BI.

Put the Kaggle CSV in data/raw/ first (python data/download_data.py does that), then run:
    python data/load_data.py
Output:
    data/sales.db                      SQLite database, table "orders" (used by the agents)
    powerbi/orders_for_powerbi.csv     the same rows for Power BI and Streamlit Cloud
Customer names are dropped from both: no agent needs them, so they are never stored (privacy).
"""
import sqlite3
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
DB = ROOT / "data" / "sales.db"
POWERBI_CSV = ROOT / "powerbi" / "orders_for_powerbi.csv"

csvs = sorted(RAW.glob("*.csv"))
if not csvs:
    sys.exit(f"No CSV found in {RAW}. Run: python data/download_data.py")

df = pd.read_csv(csvs[0], encoding="latin-1")
df.columns = [c.strip().lower().replace(" ", "_").replace("-", "_") for c in df.columns]
for col in ("order_date", "ship_date"):
    if col in df.columns:
        df[col] = pd.to_datetime(df[col], errors="coerce").dt.strftime("%Y-%m-%d")
df = df.drop(columns=["customer_name"], errors="ignore")

with sqlite3.connect(DB) as con:
    df.to_sql("orders", con, if_exists="replace", index=False)
print(f"Loaded {len(df)} rows from {csvs[0].name} into {DB.relative_to(ROOT)} (table: orders)")
print("Columns:", ", ".join(df.columns))

df.to_csv(POWERBI_CSV, index=False)
print(f"Saved {POWERBI_CSV.relative_to(ROOT)} (customer names removed from both files)")
