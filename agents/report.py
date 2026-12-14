"""Report agent: collects results from the other agents (KPIs, Forecast, Risk), asks the LLM to write
an executive summary, FACT-CHECKS every number in that summary against the real data, and builds a PDF.

Run alone:  python -m agents.report   (from the project folder)
Flow:  KPIs + Forecast agent + Risk agent  ->  LLM summary  ->  number check (self-reflection)  ->  PDF
"""
import io
import re
from datetime import datetime
from pathlib import Path

from fpdf import FPDF

from agents import forecast as fc_agent
from agents import risk as risk_agent
from tools.sql_tool import get_kpis, run_query

ROOT = Path(__file__).resolve().parents[1]
REPORTS_DIR = ROOT / "reports"

SUMMARY_PROMPT = """You are the Chief Analyst of a retail company. Write a one-page executive summary
for the CEO. All money is in US dollars. Use ONLY the facts below, copy numbers exactly as written.

KEY NUMBERS (whole period {start} to {end}):
{kpis}

SALES FORECAST for the next {h} months (back-test error MAPE {mape:.1f}%):
{forecast}

RISKS FOUND:
Loss-making sub-categories:
{loss_sub}
Top loss-making products:
{loss_prod}
Biggest sales drops vs same month last year:
{drops}
Average profit per order line by discount level:
{discount}

Write exactly these 3 sections with these headings:
HEADLINE: one sentence on overall business health.
KEY FINDINGS: 4-5 short bullet points starting with "- ", most important first.
RECOMMENDATIONS: 3 short bullet points starting with "- ", each a clear action.
Do NOT calculate new numbers or percentages yourself; only quote numbers that appear above.
No markdown symbols like ** or #. A negative profit is a loss."""


# ---------- 1. collect facts from the other agents ----------
def collect(horizon=3, db_path=None) -> dict:
    k = get_kpis(db_path=db_path)
    rng = run_query("SELECT MIN(order_date) AS start, MAX(order_date) AS end FROM orders", db_path=db_path)
    fc = fc_agent.forecast("sales", horizon, db_path=db_path)
    risks = risk_agent.scan(db_path=db_path)
    return {"kpis": k, "start": rng["start"][0], "end": rng["end"][0], "forecast": fc, "risks": risks}


def _table(df, n=5):
    return df.head(n).to_string(index=False, float_format=lambda v: f"{v:,.2f}") if not df.empty else "(none)"


def facts_text(f: dict) -> dict:
    k = f["kpis"]
    kpis = (f"Total sales: ${k['sales']:,.2f}\nTotal profit: ${k['profit']:,.2f}\n"
            f"Profit margin: {k['margin']:.1f}%\nOrders: {k['orders']:,}\nCustomers: {k['customers']:,}")
    r = f["risks"]
    return {"kpis": kpis, "start": f["start"], "end": f["end"], "h": len(f["forecast"]["forecast"]),
            "mape": f["forecast"]["mape"], "forecast": _table(f["forecast"]["forecast"], 12),
            "loss_sub": _table(r["loss_sub"]), "loss_prod": _table(r["loss_prod"]),
            "drops": _table(r["drops"]), "discount": _table(r["discount"], 20)}


# ---------- 2. self-check: every number the LLM wrote must exist in the facts ----------
NUM = re.compile(r"-?\d[\d,]*\.?\d*")


def _numbers(text: str) -> list:
    out = []
    for m in NUM.findall(text):
        m = m.replace(",", "").rstrip(".")
        try:
            out.append(float(m))
        except ValueError:
            pass
    return out


def check_numbers(summary: str, facts: str, tol=0.003) -> list:
    """Return numbers in the summary that do NOT match any number in the facts (0.3% tolerance).
    Small numbers (< 10) like '3 months' or '2 actions' are skipped. Rounded versions are accepted,
    e.g. facts 2,297,200.86 and summary '$2.3 million' or '2,297,201'."""
    known = [abs(x) for x in _numbers(facts)]
    bad = []
    for raw in re.finditer(r"-?\d[\d,]*(?:\.\d+)?(?:\s*(million|thousand|k|m)\b)?", summary, re.I):
        txt = raw.group(0).strip().rstrip(",")
        nums = _numbers(txt)
        if not nums:
            continue
        v = abs(nums[0])
        unit = (raw.group(1) or "").lower()
        v *= {"million": 1e6, "m": 1e6, "thousand": 1e3, "k": 1e3}.get(unit, 1)
        if v < 10 or 1900 <= v <= 2100:   # skip tiny counts and years
            continue
        if not any(abs(v - x) <= tol * max(x, 1) for x in known):
            bad.append(txt)
    return bad


# ---------- 3. write the summary (with one retry if numbers are wrong) ----------
def write_summary(f: dict, llm) -> dict:
    ft = facts_text(f)
    prompt = SUMMARY_PROMPT.format(**ft)
    all_facts = "\n".join(str(v) for v in ft.values())
    summary = llm.invoke(prompt).content.strip()
    bad = check_numbers(summary, all_facts)
    attempts = 1
    if bad:   # reflection: tell the LLM what was wrong and ask it to fix it
        attempts = 2
        fix = (prompt + f"\n\nYour previous answer used numbers that are NOT in the facts: {', '.join(bad)}."
               f"\nRewrite the summary using only numbers from the facts.\nPrevious answer:\n{summary}")
        summary = llm.invoke(fix).content.strip()
        bad = check_numbers(summary, all_facts)
    return {"summary": summary, "unverified": bad, "attempts": attempts}


# ---------- 4. PDF ----------
def _safe(text) -> str:
    """Built-in PDF fonts only know Latin-1, so replace fancy characters."""
    rep = {"’": "'", "‘": "'", "“": '"', "”": '"', "–": "-", "—": "-",
           "•": "-", "₹": "Rs ", "…": "...", "→": "->", "≈": "~", "≥": ">=", "≤": "<=", "✓": "",
           "\u00a0": " ", "*": "", "#": ""}
    s = str(text)
    for a, b in rep.items():
        s = s.replace(a, b)
    return s.encode("latin-1", "ignore").decode("latin-1")   # anything else is dropped, not shown as "?"


def _chart_png(f: dict):
    """Sales history (last 24 months) + forecast as a PNG. Returns None if matplotlib is missing."""
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        return None
    hist = f["forecast"]["history"].tail(24)
    fut = f["forecast"]["forecast"]
    fig, ax = plt.subplots(figsize=(8, 3), dpi=150)
    ax.plot(hist["month"], hist["actual"], marker="o", ms=3, color="#1f6feb", label="Actual sales")
    # start the dashed line at the last actual month so the chart has no gap
    ax.plot([hist["month"].iloc[-1]] + list(fut["month"]), [hist["actual"].iloc[-1]] + list(fut["forecast"]),
            marker="o", ms=3, ls="--", color="#e8590c", label="Forecast")
    ax.fill_between(fut["month"], fut["low"], fut["high"], color="#e8590c", alpha=0.15, label="80% range")
    ax.set_xticks(list(hist["month"][::3]) + list(fut["month"][-1:]))
    ax.tick_params(axis="x", labelrotation=45, labelsize=7)
    ax.tick_params(axis="y", labelsize=7)
    ax.yaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"${v/1000:,.0f}K"))
    ax.legend(fontsize=7, frameon=False)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    buf = io.BytesIO()
    fig.savefig(buf, format="png")
    plt.close(fig)
    buf.seek(0)
    return buf


class _PDF(FPDF):
    def header(self):
        self.set_font("Helvetica", "B", 9)
        self.set_text_color(120)
        self.cell(0, 6, "Retail Sales BI Copilot  |  Executive Report", align="R")
        self.ln(8)
        self.set_text_color(0)

    def footer(self):
        self.set_y(-12)
        self.set_font("Helvetica", "I", 7)
        self.set_text_color(120)
        self.cell(0, 5, f"AI-generated from sales.db. Verify before decisions.  Page {self.page_no()}", align="C")


def _df_table(pdf, df, widths, money_cols=()):
    pdf.set_font("Helvetica", "B", 8)
    pdf.set_fill_color(230, 236, 245)
    for col, w in zip(df.columns, widths):
        pdf.cell(w, 6, _safe(col), border=1, fill=True)
    pdf.ln()
    pdf.set_font("Helvetica", "", 8)
    for _, row in df.iterrows():
        for col, w in zip(df.columns, widths):
            v = row[col]
            if isinstance(v, float):
                v = (("-" if v < 0 else "") + f"${abs(v):,.0f}") if col in money_cols else f"{v:,.1f}"
            txt = _safe(v)
            while pdf.get_string_width(txt) > w - 2 and len(txt) > 4:
                txt = txt[:-4] + "..."
            pdf.cell(w, 5.5, txt, border=1)
        pdf.ln()
    pdf.ln(3)


def _heading(pdf, text):
    if pdf.get_y() > pdf.h - 60:      # never leave a heading alone at the bottom of a page
        pdf.add_page()
    pdf.set_font("Helvetica", "B", 12)
    pdf.set_text_color(31, 111, 235)
    pdf.cell(0, 8, _safe(text), new_x="LMARGIN", new_y="NEXT")
    pdf.set_text_color(0)


def build_pdf(f: dict, s: dict) -> bytes:
    pdf = _PDF()
    pdf.set_auto_page_break(True, margin=15)
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 18)
    pdf.cell(0, 10, "Executive Sales Report", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 9)
    pdf.set_text_color(100)
    pdf.cell(0, 5, f"Data: {f['start']} to {f['end']}   |   Generated: {datetime.now():%d %b %Y, %I:%M %p}",
             new_x="LMARGIN", new_y="NEXT")
    pdf.set_text_color(0)
    pdf.ln(4)

    # KPI boxes
    k = f["kpis"]
    boxes = [("Total Sales", f"${k['sales']:,.0f}"), ("Total Profit", f"${k['profit']:,.0f}"),
             ("Margin", f"{k['margin']:.1f}%"), ("Orders", f"{k['orders']:,}"), ("Customers", f"{k['customers']:,}")]
    w = (pdf.w - 20) / 5
    y = pdf.get_y()
    for i, (label, val) in enumerate(boxes):
        x = 10 + i * w
        pdf.set_fill_color(240, 244, 250)
        pdf.rect(x + 1, y, w - 2, 18, style="F")
        pdf.set_xy(x + 1, y + 2)
        pdf.set_font("Helvetica", "", 8)
        pdf.cell(w - 2, 4, label, align="C")
        pdf.set_xy(x + 1, y + 8)
        pdf.set_font("Helvetica", "B", 12)
        pdf.cell(w - 2, 7, val, align="C")
    pdf.set_y(y + 24)

    # LLM summary
    _heading(pdf, "Executive summary")
    pdf.set_font("Helvetica", "", 10)
    for line in _safe(s["summary"]).splitlines():
        line = line.strip()
        if not line:
            pdf.ln(2)
            continue
        is_head = line.rstrip(":").upper() in ("HEADLINE", "KEY FINDINGS", "RECOMMENDATIONS") or \
            line.upper().startswith(("HEADLINE:", "KEY FINDINGS:", "RECOMMENDATIONS:"))
        pdf.set_font("Helvetica", "B" if is_head else "", 10)
        pdf.multi_cell(0, 5.5, line, new_x="LMARGIN", new_y="NEXT")
    if s["unverified"]:
        pdf.set_font("Helvetica", "I", 8)
        pdf.set_text_color(200, 60, 0)
        pdf.multi_cell(0, 4.5, _safe("Fact-check warning: these numbers could not be matched to the data: "
                                     + ", ".join(s["unverified"])), new_x="LMARGIN", new_y="NEXT")
        pdf.set_text_color(0)
    else:
        pdf.set_font("Helvetica", "I", 8)
        pdf.set_text_color(0, 130, 60)
        pdf.cell(0, 5, "Fact-check passed: every number in the summary matches the database.",
                 new_x="LMARGIN", new_y="NEXT")
        pdf.set_text_color(0)
    pdf.ln(3)

    # forecast
    _heading(pdf, f"Sales forecast (back-test error {f['forecast']['mape']:.1f}%)")
    png = _chart_png(f)
    if png:
        pdf.image(png, w=pdf.w - 20)
        pdf.ln(2)
    _df_table(pdf, f["forecast"]["forecast"], [40, 45, 45, 45], money_cols=("forecast", "low", "high"))

    # risks
    r = f["risks"]
    _heading(pdf, "Risk alerts")
    pdf.set_font("Helvetica", "B", 9)
    pdf.cell(0, 6, "Loss-making sub-categories", new_x="LMARGIN", new_y="NEXT")
    if not r["loss_sub"].empty:
        _df_table(pdf, r["loss_sub"], [35, 35, 40, 40, 30], money_cols=("sales", "profit"))
    pdf.set_font("Helvetica", "B", 9)
    pdf.cell(0, 6, "Top loss-making products", new_x="LMARGIN", new_y="NEXT")
    if not r["loss_prod"].empty:
        _df_table(pdf, r["loss_prod"], [95, 30, 30, 35], money_cols=("profit",))
    pdf.set_font("Helvetica", "B", 9)
    pdf.cell(0, 6, "Biggest sales drops vs same month last year", new_x="LMARGIN", new_y="NEXT")
    if not r["drops"].empty:
        _df_table(pdf, r["drops"].head(5), [30, 30, 40, 40, 40], money_cols=("sales", "last_year"))
    else:
        pdf.set_font("Helvetica", "", 9)
        pdf.cell(0, 5, "No big drops found.", new_x="LMARGIN", new_y="NEXT")
    return bytes(pdf.output())


# ---------- main entry ----------
def generate(llm, horizon=3, db_path=None, save=True) -> dict:
    f = collect(horizon, db_path)
    s = write_summary(f, llm)
    pdf = build_pdf(f, s)
    path = None
    if save:
        REPORTS_DIR.mkdir(exist_ok=True)
        path = REPORTS_DIR / f"executive_report_{datetime.now():%Y%m%d_%H%M}.pdf"
        path.write_bytes(pdf)
    return {**s, "pdf": pdf, "path": path, "facts": f}


if __name__ == "__main__":   # run from the project folder:  python -m agents.report
    from core.llm import get_llm
    out = generate(get_llm())
    print(out["summary"])
    print("\nUnverified numbers:", out["unverified"] or "none")
    print("Saved:", out["path"])
