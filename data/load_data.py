"""Load the Superstore CSV into SQLite.
Download 'Sample - Superstore.csv' from Kaggle and put it in data/raw/ first.
Run from the project folder:  python data/load_data.py
"""
import sqlite3
import sys
from pathlib import Path
import pandas as pd

RAW = Path("data/raw")
DB = Path("data/sales.db")

csvs = list(RAW.glob("*.csv"))
if not csvs:
    sys.exit("No CSV found in data/raw/. Download the Superstore dataset first.")

df = pd.read_csv(csvs[0], encoding="latin-1")
df.columns = [c.strip().lower().replace(" ", "_").replace("-", "_") for c in df.columns]
for col in ("order_date", "ship_date"):
    if col in df.columns:
        df[col] = pd.to_datetime(df[col], errors="coerce").dt.strftime("%Y-%m-%d")

with sqlite3.connect(DB) as con:
    df.to_sql("orders", con, if_exists="replace", index=False)

print(f"Loaded {len(df)} rows from {csvs[0].name} into {DB} (table: orders)")
print("Columns:", ", ".join(df.columns))
