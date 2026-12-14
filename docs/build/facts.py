"""Numbers used in the report and the slides, computed from the project itself.

Nothing here is typed by hand: totals come from data/sales.db, the forecast
and the discount limit come from the agents' own code, and the test count
comes from pytest. If the data or the code changes, rebuild the documents.
"""
import calendar
import subprocess
import sys
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from agents import forecast as fc  # noqa: E402
from agents import risk  # noqa: E402
from tools.sql_tool import ensure_db, run_query  # noqa: E402


def _one(sql):
    return run_query(sql).iloc[0].tolist()


def count_tests() -> int:
    out = subprocess.run([sys.executable, "-m", "pytest", "--collect-only", "-q"], cwd=ROOT,
                         capture_output=True, text=True).stdout
    return sum(1 for line in out.splitlines() if "::" in line)


def test_list() -> list[tuple[str, str]]:
    """(file, test name) for every collected test, in run order."""
    out = subprocess.run([sys.executable, "-m", "pytest", "--collect-only", "-q"], cwd=ROOT,
                         capture_output=True, text=True).stdout
    rows = []
    for line in out.splitlines():
        if "::" in line:
            file, name = line.split("::", 1)
            rows.append((Path(file).name, name))
    return rows


@lru_cache(maxsize=1)
def get_facts() -> dict:
    ensure_db()
    lines, orders, customers, first, last = _one(
        "SELECT COUNT(*), COUNT(DISTINCT order_id), COUNT(DISTINCT customer_id), MIN(order_date), "
        "MAX(order_date) FROM orders")
    sales, profit = _one("SELECT SUM(sales), SUM(profit) FROM orders")
    year = run_query("SELECT substr(order_date,1,4) AS y, SUM(sales) AS s, SUM(profit) AS p FROM orders "
                     "GROUP BY y ORDER BY y")
    s16, s17 = year["s"].iloc[-2], year["s"].iloc[-1]
    p16, p17 = year["p"].iloc[-2], year["p"].iloc[-1]
    loss_30 = _one("SELECT SUM(profit) FROM orders WHERE discount >= 0.3")[0]
    tables = _one("SELECT SUM(profit), SUM(profit)*100.0/SUM(sales) FROM orders WHERE sub_category='Tables'")
    region = run_query("SELECT region, SUM(sales) AS s, SUM(profit) AS p, SUM(profit)*100.0/SUM(sales) AS m "
                       "FROM orders GROUP BY region ORDER BY p DESC")
    central = float(region.loc[region.region == "Central", "m"].iloc[0])
    states = run_query("SELECT state, SUM(profit) AS p FROM orders GROUP BY state ORDER BY p")
    safe, first_neg = risk.discount_limit(risk.discount_impact())
    f = fc.forecast("sales", 3)
    months = [(calendar.month_abbr[int(m[5:7])], float(v)) for m, v in zip(f["forecast"]["month"],
                                                                            f["forecast"]["forecast"])]
    drops = risk.sales_drops()
    category = run_query("SELECT category, SUM(sales) AS s, SUM(profit) AS p, SUM(profit)*100.0/SUM(sales) AS m "
                         "FROM orders GROUP BY category ORDER BY p DESC")
    orders_year = run_query("SELECT substr(order_date,1,4) AS y, COUNT(DISTINCT order_id) AS n FROM orders "
                            "GROUP BY y ORDER BY y")
    return {
        "lines": int(lines), "orders": int(orders), "customers": int(customers),
        "first_date": first, "last_date": last,
        "sales": float(sales), "profit": float(profit),
        "sales_m": sales / 1e6, "profit_k": profit / 1e3, "margin": profit * 100 / sales,
        "sales_growth": (s17 / s16 - 1) * 100, "profit_growth": (p17 / p16 - 1) * 100,
        "years": year, "regions": region,
        "loss_30": float(loss_30), "tables_profit": float(tables[0]), "tables_margin": float(tables[1]),
        "central_margin": central, "texas": float(states.p.iloc[0]), "worst_state": states.state.iloc[0],
        "safe_cap": safe, "first_negative": first_neg,
        "forecast": months, "forecast_table": f["forecast"], "mape": f["mape"],
        "drops": drops, "tests": count_tests(),
        "category": category, "loss_sub": risk.loss_subcategories(), "loss_products": risk.loss_products(),
        "discount": risk.discount_impact(), "states": states,
        "orders_growth": (orders_year.n.iloc[-1] / orders_year.n.iloc[-2] - 1) * 100,
        "margin_16": p16 * 100 / s16, "margin_17": p17 * 100 / s17,
    }


if __name__ == "__main__":
    for k, v in get_facts().items():
        if not hasattr(v, "shape"):
            print(f"{k:16} {v}")
