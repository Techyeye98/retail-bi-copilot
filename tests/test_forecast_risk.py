"""Forecast and Risk agents on a small synthetic database (no LLM needed)."""
import sqlite3
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))
from agents import forecast, risk


def make_db(tmp_path):
    db = tmp_path / "t.db"
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE orders(order_date TEXT, region TEXT, category TEXT, sub_category TEXT, "
                "product_name TEXT, sales REAL, profit REAL, discount REAL)")
    rows = []
    for y in (2015, 2016, 2017):
        for m in range(1, 13):
            base = 1000 + 50 * (y - 2015) * 12 + 300 * (m in (11, 12))
            east = base * (0.3 if (y, m) == (2017, 5) else 1)   # planted drop
            rows += [(f"{y}-{m:02d}-10", "West", "Furniture", "Tables", "Desk A", base, -20, 0.4),
                     (f"{y}-{m:02d}-12", "East", "Technology", "Phones", "Phone B", east, 30, 0.0)]
    con.executemany("INSERT INTO orders VALUES (?,?,?,?,?,?,?,?)", rows)
    con.commit(); con.close()
    return db


def test_forecast_shape(tmp_path):
    r = forecast.forecast(horizon=4, db_path=make_db(tmp_path))
    fc = r["forecast"]
    assert len(fc) == 4 and fc["month"].iloc[0] == "2018-01"
    assert (fc["low"] <= fc["forecast"]).all() and (fc["forecast"] <= fc["high"]).all()
    assert r["mape"] >= 0


def test_risk_finds_planted_problems(tmp_path):
    f = risk.scan(db_path=make_db(tmp_path))
    assert ((f["drops"]["region"] == "East") & (f["drops"]["month"] == "2017-05")).any()
    assert list(f["loss_sub"]["sub_category"]) == ["Tables"]
    assert f["discount"].set_index("discount_pct").loc[40, "avg_profit"] < 0
