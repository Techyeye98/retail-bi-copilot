"""Forecast agent: predicts the next months of sales with Holt-Winters (trend + yearly seasonality),
checks its own accuracy on the last 6 known months, and explains the forecast in plain language."""
import numpy as np
import pandas as pd
from statsmodels.tsa.holtwinters import ExponentialSmoothing

from tools.sql_tool import run_query

EXPLAIN_PROMPT = """You are a business analyst. Explain this sales forecast to a manager in 4-5 sentences.
Metric: {metric} ({scope})
Last 12 actual months:
{history}
Forecast for the next {h} months (with 80% range):
{forecast}
Back-test error on the last 6 known months (MAPE): {mape:.1f}%

Say what the forecast expects, which month is highest/lowest and why (seasonality or trend),
how reliable it is (based on MAPE), and one action for the business. Numbers are in US dollars.
Use only these numbers."""


METRICS = ("sales", "profit")
MIN_MONTHS = 18          # 12 months to learn from + 6 months to test the model


def monthly_series(metric="sales", region=None, category=None, db_path=None) -> pd.Series:
    if metric not in METRICS:
        raise ValueError(f"Unknown metric: {metric}. Use one of {', '.join(METRICS)}.")
    where, params = [], []
    if region:
        where.append("region = ?")
        params.append(region)
    if category:
        where.append("category = ?")
        params.append(category)
    w = ("WHERE " + " AND ".join(where)) if where else ""
    df = run_query(f"SELECT strftime('%Y-%m', order_date) AS month, SUM({metric}) AS value "
                   f"FROM orders {w} GROUP BY month ORDER BY month", limit=1000, db_path=db_path, params=params)
    if df.empty:
        raise ValueError("No sales data found for this region / category.")
    s = df.set_index(pd.PeriodIndex(df["month"], freq="M"))["value"].astype(float)
    return s.asfreq("M", fill_value=0.0)


def _fit(s: pd.Series):
    seasonal = "add" if len(s) >= 24 else None
    return ExponentialSmoothing(s.values, trend="add", seasonal=seasonal,
                                seasonal_periods=12 if seasonal else None).fit()


def forecast(metric="sales", horizon=3, region=None, category=None, db_path=None) -> dict:
    s = monthly_series(metric, region, category, db_path)
    if len(s) < MIN_MONTHS:
        raise ValueError(f"Need at least {MIN_MONTHS} months of data to forecast, found {len(s)}.")

    # back-test: train without the last 6 months, compare with what really happened
    test = 6
    bt = _fit(s.iloc[:-test]).forecast(test)
    actual = s.iloc[-test:].values
    mape = float(np.mean(np.abs((actual - bt) / np.where(actual == 0, 1, actual))) * 100)

    model = _fit(s)
    pred = model.forecast(horizon)
    resid_sd = float(np.std(model.resid))
    future = pd.period_range(s.index[-1] + 1, periods=horizon, freq="M")
    fc = pd.DataFrame({"month": future.astype(str), "forecast": pred.round(2),
                       "low": (pred - 1.28 * resid_sd).round(2), "high": (pred + 1.28 * resid_sd).round(2)})
    hist = pd.DataFrame({"month": s.index.astype(str), "actual": s.values.round(2)})
    return {"metric": metric, "region": region, "category": category, "history": hist,
            "forecast": fc, "mape": mape}


def explain(result: dict, llm) -> str:
    scope = ", ".join(x for x in (result["region"], result["category"]) if x) or "all regions, all categories"
    fmt = lambda v: f"{v:,.2f}"
    return llm.invoke(EXPLAIN_PROMPT.format(
        metric=result["metric"], scope=scope, h=len(result["forecast"]), mape=result["mape"],
        history=result["history"].tail(12).to_string(index=False, float_format=fmt),
        forecast=result["forecast"].to_string(index=False, float_format=fmt))).content
