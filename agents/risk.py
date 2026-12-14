"""Risk agent: scans the data for business risks without being asked.
Checks: (1) big sales drops per region vs the same month last year,
(2) loss-making sub-categories and products, (3) discount levels where profit turns negative."""
import pandas as pd

from tools.sql_tool import run_query

SUMMARY_PROMPT = """You are a risk analyst writing an alert summary for a sales manager.
Findings from the data (US dollars):

Big sales drops by region (vs same month last year):
{drops}

Loss-making sub-categories:
{loss_sub}

Top loss-making products:
{loss_prod}

Average profit by discount level:
{discount}

Write 5-7 bullet points: the most serious risks first, each with its number, then 2 clear
recommendations. Use only these numbers. A negative profit is a loss.
High discounts are a CAUSE of the losses, so never recommend more or bigger discounts for loss-making products.
{limit_rule}
Keep it short: no more than 120 words, no sub-bullets."""


def sales_drops(drop_limit=-25.0, recent_months=12, db_path=None) -> pd.DataFrame:
    """Months where a region sold much less than in the SAME month last year.
    Year-over-year comparison removes normal seasonality (e.g. January is always slower than December)."""
    df = run_query("SELECT region, strftime('%Y-%m', order_date) AS month, SUM(sales) AS sales "
                   "FROM orders GROUP BY region, month ORDER BY region, month", limit=1000, db_path=db_path)
    df["last_year"] = df.groupby("region")["sales"].shift(12)
    df["yoy_change_pct"] = (df["sales"] - df["last_year"]) / df["last_year"] * 100
    recent = sorted(df["month"].unique())[-recent_months:]
    out = df[(df["yoy_change_pct"] <= drop_limit) & df["month"].isin(recent)][["region", "month", "sales", "last_year", "yoy_change_pct"]]
    return out.sort_values("yoy_change_pct").round(2).reset_index(drop=True)


def loss_subcategories(db_path=None) -> pd.DataFrame:
    return run_query("SELECT category, sub_category, ROUND(SUM(sales),2) AS sales, ROUND(SUM(profit),2) AS profit, "
                     "ROUND(100.0*SUM(profit)/SUM(sales),1) AS margin_pct FROM orders "
                     "GROUP BY category, sub_category HAVING SUM(profit) < 0 ORDER BY profit", db_path=db_path)


def loss_products(top=5, db_path=None) -> pd.DataFrame:
    return run_query(f"SELECT product_name, sub_category, ROUND(SUM(profit),2) AS profit, "
                     f"ROUND(AVG(discount)*100,1) AS avg_discount_pct FROM orders "
                     f"GROUP BY product_name, sub_category ORDER BY profit LIMIT {top}", db_path=db_path)


def discount_impact(db_path=None) -> pd.DataFrame:
    return run_query("SELECT CAST(ROUND(discount*100) AS INTEGER) AS discount_pct, COUNT(*) AS order_lines, "
                     "ROUND(AVG(profit),2) AS avg_profit, ROUND(SUM(profit),2) AS total_profit "
                     "FROM orders GROUP BY discount_pct ORDER BY discount_pct", db_path=db_path)


def scan(db_path=None) -> dict:
    return {"drops": sales_drops(db_path=db_path), "loss_sub": loss_subcategories(db_path=db_path),
            "loss_prod": loss_products(db_path=db_path), "discount": discount_impact(db_path=db_path)}


def discount_limit(discount: pd.DataFrame):
    """(highest discount % that still makes a profit, lowest discount % that loses money) - computed, not guessed."""
    if discount is None or discount.empty:
        return None, None
    neg = discount[discount["avg_profit"] < 0]["discount_pct"]
    if neg.empty:
        return None, None
    first_neg = int(neg.min())
    pos = discount[(discount["avg_profit"] >= 0) & (discount["discount_pct"] < first_neg)]["discount_pct"]
    return (int(pos.max()) if not pos.empty else 0), first_neg


def limit_rule(discount: pd.DataFrame) -> str:
    safe, first_neg = discount_limit(discount)
    if first_neg is None:
        return ""
    return (f"Fact: average profit is positive up to {safe}% discount and turns negative from {first_neg}% discount. "
            f"If you recommend a discount cap, it must be {safe}% or less (never {first_neg}%).")


def summarize(findings: dict, llm) -> str:
    t = lambda df: df.to_string(index=False) if not df.empty else "(none)"
    return llm.invoke(SUMMARY_PROMPT.format(limit_rule=limit_rule(findings.get("discount")),
                                            **{k: t(v) for k, v in findings.items()})).content
