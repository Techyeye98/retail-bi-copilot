"""Download the Superstore dataset from Kaggle straight into data/raw/.
Run from anywhere:  python data/download_data.py
"""
import shutil
from pathlib import Path

import kagglehub

RAW = Path(__file__).resolve().parent / "raw"
RAW.mkdir(exist_ok=True)

cache = Path(kagglehub.dataset_download("vivek468/superstore-dataset-final"))
print("Downloaded to Kaggle cache:", cache)

csvs = list(cache.rglob("*.csv"))
if not csvs:
    raise SystemExit("No CSV found in the download.")

for f in csvs:
    shutil.copy2(f, RAW / f.name)
    print("Saved:", RAW / f.name)
