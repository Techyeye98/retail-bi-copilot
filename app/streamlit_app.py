"""Retail Sales BI Copilot - run from the project folder:  python -m streamlit run app/streamlit_app.py"""
import calendar
import html
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT))
sys.path.append(str(Path(__file__).resolve().parent))

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

import ui
from agents import forecast as fc_agent
from agents import report as report_agent
from agents import risk as risk_agent
from agents.analyst import ask
from agents.planner import Copilot, describe
from core import audit
from core.llm import get_llm, settings
from tools.sql_tool import ensure_db, get_kpis, run_query

st.set_page_config(page_title="Retail Sales BI Copilot", page_icon=":material/insights:", layout="wide")
ui.setup()
try:
    ensure_db()
except Exception as e:   # no database and no CSV: explain what to run instead of showing a crash
    st.error(f"The sales database is missing. {e}", icon=":material/database:")
    st.stop()

REGIONS = ["All", "Central", "East", "South", "West"]
CATEGORIES = ["All", "Furniture", "Office Supplies", "Technology"]
AGENT_NAMES = {"analyst": "Analyst", "forecast": "Forecast", "risk": "Risk", "knowledge": "Knowledge (RAG)",
               "report": "Report"}


# ---------------- cached resources ----------------
@st.cache_resource
def load_llm():
    return get_llm()


@st.cache_resource
def load_copilot():
    return Copilot(load_llm())


@st.cache_data
def kpis():
    return get_kpis()


@st.cache_data
def yearly():
    return run_query("SELECT strftime('%Y', order_date) AS year, SUM(sales) AS sales, SUM(profit) AS profit, "
                     "COUNT(DISTINCT order_id) AS orders, COUNT(DISTINCT customer_id) AS customers "
                     "FROM orders GROUP BY year ORDER BY year")


@st.cache_data
def q(sql):
    return run_query(sql, limit=1000)


@st.cache_data
def row_count():
    return int(run_query("SELECT COUNT(*) AS n FROM orders")["n"][0])


def friendly_error(e: Exception) -> str:
    """Turn a technical exception into a message a user can act on."""
    text = f"{type(e).__name__}: {e}"
    if isinstance(e, ValueError) and ".env" in str(e):
        return str(e)
    if any(w in text.lower() for w in ("connect", "refused", "timed out", "timeout", "unreachable")):
        try:
            provider, model = settings()
        except ValueError as bad:
            return str(bad)
        if provider == "ollama":
            return (f"Could not reach the local LLM ({model}). Start the Ollama app, run "
                    f"`ollama pull {model}`, then try again.")
        return f"Could not reach the {provider} API. Check the internet connection and the API key in .env."
    return text


def run_agent(label, fn, *args, **kwargs):
    """Run an agent call; on failure show a clear error in the page instead of a crash, and return None."""
    try:
        return fn(*args, **kwargs)
    except Exception as e:
        audit.log("error", where=label, error=f"{type(e).__name__}: {e}")
        st.error(f"{label} could not finish. {friendly_error(e)}", icon=":material/error:")
        return None


# ---------------- shared pieces ----------------
def auto_chart(df):
    """Simple chart when the result is one label column + one number column."""
    if df is None or df.empty or len(df.columns) < 2 or len(df) > 60:
        return None
    x, y = df.columns[0], df.columns[-1]
    if not pd.api.types.is_numeric_dtype(df[y]):
        return None
    if df[x].astype(str).str.match(r"^\d{4}(-\d{2})?$").all():
        fig = px.line(df, x=x, y=y, markers=True)
    else:
        d = df.sort_values(y)
        fig = px.bar(d, x=y, y=x, orientation="h")
        fig.update_traces(marker_color=[ui.CRITICAL if v < 0 else ui.BLUE for v in d[y]])
        fig.update_layout(hovermode="closest", height=max(260, 28 * len(d) + 60))
    fig.update_layout(xaxis_title=None, yaxis_title=None)
    return fig


def show_analyst(result, key="a"):
    if result.get("blocked"):
        st.warning(f"Blocked by the safety guardrail. {result['blocked']} This copilot can only read data.",
                   icon=":material/shield:")
        with st.expander("Query that was blocked"):
            st.code(result["sql"], language="sql")
        return
    if result["error"]:
        st.error("Could not answer this question after retries.", icon=":material/error:")
        st.code(result["error"])
        return
    ui.md(result["answer"])
    fig = auto_chart(result["data"])
    if fig:
        ui.chart(fig, key=f"chart_{key}")
    with st.expander(f"SQL and data  ·  {result['attempts']} attempt(s)"):
        st.code(result["sql"], language="sql")
        st.dataframe(result["data"], width="stretch", hide_index=True)


def forecast_chart(r):
    hist, fut = r["history"].tail(24), r["forecast"]
    fig = go.Figure()
    fig.add_scatter(x=list(fut["month"]) + list(fut["month"])[::-1], y=list(fut["high"]) + list(fut["low"])[::-1],
                    fill="toself", fillcolor="rgba(244,114,48,0.15)", mode="none", name="80% range",
                    hoverinfo="skip")
    fig.add_scatter(x=hist["month"], y=hist["actual"], mode="lines+markers", name="Actual",
                    line=dict(color=ui.BLUE), marker=dict(size=6))
    # connect the last actual month to the forecast so the line does not jump
    fig.add_scatter(x=[hist["month"].iloc[-1]] + list(fut["month"]),
                    y=[hist["actual"].iloc[-1]] + list(fut["forecast"]), mode="lines+markers", name="Forecast",
                    line=dict(color=ui.ORANGE, dash="dash"), marker=dict(size=6))
    fig.update_layout(height=340, yaxis_tickformat="$,.0f")
    return fig


def discount_chart(d):
    fig = px.bar(d, x="discount_pct", y="avg_profit",
                 labels={"discount_pct": "Discount %", "avg_profit": "Avg profit per order line"})
    fig.update_traces(marker_color=[ui.CRITICAL if v < 0 else ui.BLUE for v in d["avg_profit"]])
    fig.update_layout(height=300, hovermode="closest", yaxis_tickformat="$,.0f",
                      title="Average profit by discount level")
    fig.update_xaxes(type="category")
    return fig


def loss_chart(df):
    d = df.sort_values("profit", ascending=False)
    fig = px.bar(d, x="profit", y="sub_category", orientation="h", labels={"profit": "Profit", "sub_category": ""})
    fig.update_traces(marker_color=ui.CRITICAL)
    fig.update_layout(height=60 + 40 * len(d), hovermode="closest", xaxis_tickformat="$,.0f",
                      title="Loss-making sub-categories")
    return fig


# ---------------- pages ----------------
def page_overview():
    k, y = kpis(), yearly().set_index("year")
    last, before = y.index[-1], y.index[-2]          # latest year in the data and the year before it
    cur, prev = y.loc[last], y.loc[before]
    ch = lambda a, b: (a - b) / b * 100
    m_cur, m_prev = cur.profit / cur.sales * 100, prev.profit / prev.sales * 100
    vs = f"{last} vs {before}"
    growth = ch(cur.sales, prev.sales)
    ui.hero("Retail command centre", "Good insights start with good questions.",
            "One dashboard, six AI agents. Ask in plain English, forecast the next months, catch risks early "
            "and get a fact-checked report for management.", ico="insights", small=False,
            facts=[("database", "Data", f"Superstore {y.index[0]}-{last}"),
                   ("table_rows", "Rows", f"{row_count():,} order lines"),
                   ("smart_toy", "Agents", "6 working together"), ("shield", "Mode", "read-only + human approval")],
            side=(ui.short_money(cur.sales), f"Sales in {last}",
                  f"{'▲' if growth >= 0 else '▼'} {abs(growth):.1f}% vs {before}"))
    margins = (y.profit / y.sales * 100).tolist()
    ui.kpi_cards([
        ("Total sales", ui.money(k["sales"]), ch(cur.sales, prev.sales), vs, "payments", "",
         y.sales.tolist()),
        ("Total profit", ui.money(k["profit"]), ch(cur.profit, prev.profit), vs, "savings", "green",
         y.profit.tolist()),
        ("Profit margin", f"{k['margin']:.1f}%", None, f"{last}: {m_cur:.1f}%  ·  {before}: {m_prev:.1f}%", "percent", "amber",
         margins),
        ("Orders", f"{k['orders']:,}", ch(cur.orders, prev.orders), vs, "shopping_cart", "",
         y.orders.tolist()),
        ("Customers", f"{k['customers']:,}", ch(cur.customers, prev.customers), vs, "group", "",
         y.customers.tolist()),
    ])

    c1, c2 = st.columns([3, 2], gap="medium")
    with c1, ui.card():
        m = q("SELECT strftime('%Y', order_date) AS year, CAST(strftime('%m', order_date) AS INTEGER) AS month, "
              f"ROUND(SUM(sales),2) AS sales FROM orders WHERE strftime('%Y', order_date) IN ('{before}','{last}') "
              "GROUP BY year, month ORDER BY year, month")
        m["month_name"] = m["month"].map(lambda i: calendar.month_abbr[int(i)])
        fig = px.line(m, x="month_name", y="sales", color="year", markers=True,
                      color_discrete_map={last: ui.BLUE, before: ui.ORANGE},
                      labels={"month_name": "", "sales": "", "year": ""}, title=f"Monthly sales, {vs}")
        fig.update_layout(yaxis_tickformat="$,.0f")
        fig.update_traces(fill="tozeroy", selector=dict(name=last), fillcolor="rgba(37,125,224,0.10)")
        ui.chart(fig)
    with c2, ui.card():
        r = q("SELECT region, ROUND(SUM(profit),2) AS profit, ROUND(SUM(sales),2) AS sales FROM orders "
              "GROUP BY region ORDER BY profit")
        fig = px.bar(r, x="profit", y="region", orientation="h", labels={"profit": "", "region": ""},
                     title="Profit by region", hover_data={"sales": ":$,.0f", "profit": ":$,.0f"})
        fig.update_traces(marker_color=ui.BLUE)
        fig.update_layout(hovermode="closest", xaxis_tickformat="$,.0f")
        ui.chart(fig)

    c3, c4 = st.columns([3, 2], gap="medium")
    with c3, ui.card():
        s = q("SELECT sub_category, ROUND(SUM(profit),2) AS profit, ROUND(100.0*SUM(profit)/SUM(sales),1) AS margin "
              "FROM orders GROUP BY sub_category ORDER BY profit")
        fig = px.bar(s, x="profit", y="sub_category", orientation="h", labels={"profit": "", "sub_category": ""},
                     title="Profit by sub-category", hover_data={"margin": ":.1f"})
        fig.update_traces(marker_color=[ui.CRITICAL if v < 0 else ui.BLUE for v in s["profit"]])
        fig.update_layout(height=520, hovermode="closest", xaxis_tickformat="$,.0f")
        ui.chart(fig)
        st.markdown('<div class="note">Red bars are sub-categories that lose money overall.</div>',
                    unsafe_allow_html=True)
    with c4:
        with ui.card():
            c = q("SELECT category, ROUND(SUM(sales),2) AS sales, ROUND(SUM(profit),2) AS profit, "
                  "ROUND(100.0*SUM(profit)/SUM(sales),1) AS margin FROM orders GROUP BY category ORDER BY sales DESC")
            ui.section("By category")
            st.dataframe(c, width="stretch", hide_index=True, column_config={
                "category": "Category",
                "sales": st.column_config.NumberColumn("Sales", format="dollar"),
                "profit": st.column_config.NumberColumn("Profit", format="dollar"),
                "margin": st.column_config.ProgressColumn("Margin %", format="%.1f%%", min_value=0, max_value=20)})
        with ui.card():
            ui.section("Power BI dashboard")
            st.markdown('<div class="note">The full interactive dashboard is in powerbi/dashboard.pbix '
                        '(2 pages: Overview, Products &amp; Risk).</div>', unsafe_allow_html=True)
            pdf = ROOT / "powerbi" / "exports" / "dashboard.pdf"
            if pdf.exists():
                st.download_button("Download dashboard PDF", pdf.read_bytes(), file_name="powerbi_dashboard.pdf",
                                   mime="application/pdf", icon=":material/download:")

    ui.heading("Meet your AI team", "Each agent does one job well. The planner decides who works on your request.")
    ui.agent_cards([
        ("account_tree", "AI Copilot", "Planner", "Splits your request into steps and waits for your approval.", "copilot"),
        ("query_stats", "Analyst", "Text to SQL", "Answers any data question with a safe, read-only SQL query.", "analyst"),
        ("trending_up", "Forecast", "Holt-Winters", "Predicts the next months and checks its own accuracy.", "forecast"),
        ("radar", "Risk", "Early warning", "Finds sales drops, loss-making products and harmful discounts.", "risk"),
        ("menu_book", "Knowledge", "RAG", "Answers policy and KPI questions from company documents, with sources.",
         "copilot"),
        ("description", "Report", "Fact-checked", "Writes the executive summary and verifies every number.", "report"),
    ])
    ui.footer()


def page_copilot():
    ui.header("Multi-agent · LangGraph", "AI Copilot",
              "Describe what you need. The planner splits it into steps, picks the right agents and waits for "
              "your approval before running anything.", ico="account_tree")
    cop = load_copilot()
    examples = ["Forecast West region sales for the next 3 months and list the main risks",
                "What is our discount policy, and which sub-categories lose money?",
                "Compare 2016 and 2017 sales by category",
                "Make the executive report"]
    with ui.card():
        with st.form("copilot_form", border=False):
            req = st.text_area("Request", height=90, placeholder=examples[0], label_visibility="collapsed")
            c1, c2 = st.columns([3, 1])
            auto = c1.toggle("Auto-approve (skip the human check)", value=False)
            go_btn = c2.form_submit_button("Make plan", type="primary")
        st.markdown('<div class="note">Try: ' + "  ·  ".join(examples[1:]) + "</div>", unsafe_allow_html=True)

    stage_box = st.empty()
    if go_btn:
        text = req.strip() or examples[0]
        st.session_state.pop("cop_out", None)
        st.session_state.pop("cop_pending", None)
        with st.spinner("Planning..."):
            plan = run_agent("The planner", cop.start, text)
        if plan and auto:
            with st.spinner("Agents are working..."):
                out = run_agent("The agents", cop.approve, plan)
            if out:
                st.session_state.cop_out = out
        elif plan:
            st.session_state.cop_pending = plan

    pend = st.session_state.get("cop_pending")
    if pend:
        with ui.card():
            how = "planned by the LLM" if pend["planner"] == "llm" else "planned by keyword rules (LLM plan was invalid)"
            ui.section("Plan for approval", f"· {how}", ico="how_to_reg")
            st.caption(pend["question"])
            ui.plan_steps([(AGENT_NAMES[s["agent"]], describe(s).split(": ", 1)[-1]) for s in pend["plan"]])
            keep = st.multiselect("Steps to run", options=list(range(len(pend["plan"]))),
                                  default=list(range(len(pend["plan"]))),
                                  format_func=lambda i: f"Step {i + 1}: {AGENT_NAMES[pend['plan'][i]['agent']]}")
            b1, b2, _ = st.columns([1, 1, 3])
            if b1.button("Approve and run", type="primary", width="stretch", disabled=not keep):
                with st.spinner("Agents are working..."):
                    out = run_agent("The agents", cop.approve, pend, plan=[pend["plan"][i] for i in sorted(keep)])
                if out:
                    st.session_state.cop_out = out
                    st.session_state.pop("cop_pending")
                    st.rerun()
            if b2.button("Reject", width="stretch"):
                cop.reject(pend, "rejected in app")
                st.session_state.pop("cop_pending")
                st.toast("Plan rejected. Nothing was run.")
                st.rerun()

    stage = 1 if st.session_state.get("cop_pending") else 2 if st.session_state.get("cop_out") else 0
    with stage_box:
        ui.pipeline(stage)

    out = st.session_state.get("cop_out")
    if out:
        with ui.card():
            ui.section("Answer", f"· {len(out['results'])} agent(s) used", ico="task_alt")
            ui.md(out["final"])
        ui.section("Details from each agent", ico="hub")
        for i, res in enumerate(out["results"]):
            label = f"{AGENT_NAMES.get(res['step']['agent'], res['kind'])}  ·  {describe(res['step']).split(': ', 1)[-1]}"
            with st.expander(label):
                show_step(res, i)


def show_step(res, key):
    kind, r = res["kind"], res["result"]
    if kind == "analyst":
        show_analyst(r, key=f"s{key}")
    elif kind == "forecast":
        ui.chart(forecast_chart(r), key=f"fc_{key}")
        st.markdown(ui.tag(f"Back-test error {r['mape']:.1f}%"), unsafe_allow_html=True)
        st.dataframe(r["forecast"], width="stretch", hide_index=True)
    elif kind == "risk":
        c1, c2 = st.columns(2)
        if not r["loss_sub"].empty:
            ui.chart(loss_chart(r["loss_sub"]), key=f"ls_{key}", where=c1)
        ui.chart(discount_chart(r["discount"]), key=f"dc_{key}", where=c2)
        st.dataframe(r["drops"], width="stretch", hide_index=True)
    elif kind == "knowledge":
        ui.md(res["text"])
        for h in r["sources"]:
            st.markdown(ui.tag(f"{h['source']} · match {h['score']}"), unsafe_allow_html=True)
            st.text(h["text"][:600])
    elif kind == "report":
        ui.md(r["summary"].replace("\n", "  \n"))
        st.download_button("Download executive PDF", r["pdf"], file_name="executive_report.pdf",
                           mime="application/pdf", key=f"pdf_{key}", icon=":material/download:")
    else:
        st.error(res["text"])


def page_analyst():
    ui.header("Text to SQL", "Ask the Analyst",
              "Ask a question about sales, profit, regions or products. The agent writes SQL, runs it read-only "
              "and explains the result.", ico="query_stats")
    st.session_state.setdefault("history", [])
    examples = ["Total sales and profit by region", "Monthly sales trend in 2017", "Top 5 sub-categories by profit",
                "Which states have the biggest loss?", "Average discount by category"]
    def pick():
        if st.session_state.ex_pick:
            st.session_state.pending = st.session_state.ex_pick
        st.session_state.ex_pick = None
    st.pills("Examples", examples, key="ex_pick", on_change=pick, label_visibility="collapsed")
    for i, item in enumerate(st.session_state.history):
        with st.chat_message("user", avatar=":material/person:"):
            st.write(item["question"])
        with st.chat_message("assistant", avatar=":material/query_stats:"):
            show_analyst(item, key=f"h{i}")
    question = st.chat_input("Ask about sales, profit, regions, products...") or st.session_state.pop("pending", None)
    if question:
        with st.chat_message("user", avatar=":material/person:"):
            st.write(question)
        with st.chat_message("assistant", avatar=":material/query_stats:"):
            with st.spinner("Writing and running SQL..."):
                result = run_agent("The Analyst agent", lambda: ask(question, load_llm()))
            if result:
                show_analyst(result, key=f"h{len(st.session_state.history)}")
        if result:
            st.session_state.history.append(result)
    if st.session_state.history and st.sidebar.button("Clear chat", width="stretch"):
        st.session_state.history = []
        st.rerun()


def page_forecast():
    ui.header("Time series", "Forecast", "Holt-Winters model with yearly seasonality. Accuracy is checked on the last "
              "6 known months before the forecast is trusted.", ico="trending_up")
    with ui.card():
        f1, f2, f3, f4, f5 = st.columns([1, 1, 1.3, 1.5, 1], vertical_alignment="bottom")
        metric = f1.selectbox("Metric", ["sales", "profit"], format_func=str.capitalize)
        region = f2.selectbox("Region", REGIONS)
        category = f3.selectbox("Category", CATEGORIES)
        horizon = f4.slider("Months ahead", 3, 12, 6)
        run = f5.button("Run forecast", type="primary")
    if run:
        with st.spinner("Forecasting..."):
            r = run_agent("The Forecast agent", fc_agent.forecast, metric, horizon,
                          None if region == "All" else region, None if category == "All" else category)
            text = run_agent("The Forecast agent's explanation", lambda: fc_agent.explain(r, load_llm())) if r else None
        if r:   # the chart and table still show if only the LLM explanation failed
            st.session_state.fc = (r, text or "No explanation, the LLM could not be reached.")
    if "fc" in st.session_state:
        r, text = st.session_state.fc
        mape = r["mape"]
        quality = "good" if mape < 20 else "use with care"
        c1, c2 = st.columns([2, 1], gap="medium")
        with c1, ui.card():
            ui.chart(forecast_chart(r))
        with c2, ui.card():
            ui.section("Accuracy", ico="target")
            st.markdown(ui.tag(f"MAPE {mape:.1f}%  ·  {quality}", "ok" if mape < 20 else "warn"),
                        unsafe_allow_html=True)
            fut = r["forecast"].rename(columns=str.capitalize)
            for c in ("Forecast", "Low", "High"):
                fut[c] = fut[c].map(ui.money)
            st.dataframe(fut, width="stretch", hide_index=True)
        with ui.card():
            ui.section("What the Forecast agent says", ico="smart_toy")
            ui.md(text)


def page_risk():
    ui.header("Early warning", "Risk alerts", "Scans the data without being asked: sales drops against the same month last "
              "year, loss-making products and discounts that destroy profit.", ico="radar")
    if st.button("Run risk scan", type="primary", icon=":material/radar:"):
        with st.spinner("Scanning..."):
            f = run_agent("The Risk agent", risk_agent.scan)
            text = run_agent("The Risk agent's summary", lambda: risk_agent.summarize(f, load_llm())) if f else None
        if f:
            st.session_state.risk = (f, text or "No summary, the LLM could not be reached.")
    if "risk" not in st.session_state:
        return
    f, text = st.session_state.risk
    neg = f["discount"][f["discount"]["avg_profit"] < 0]
    ui.kpi_cards([
        ("Sales drops, last 12 months", str(len(f["drops"])), None, "region-months down 25%+ YoY", "trending_down", "red"),
        ("Loss-making sub-categories", str(len(f["loss_sub"])), None, ", ".join(f["loss_sub"]["sub_category"]),
         "inventory_2", "red"),
        ("Biggest product loss", ui.money(f["loss_prod"]["profit"].min()) if not f["loss_prod"].empty else "none", None,
         (f["loss_prod"]["product_name"].iloc[0][:32] + "…") if not f["loss_prod"].empty else "", "money_off", "red"),
        ("Profit turns negative at", f"{neg['discount_pct'].min()}%" if not neg.empty else "none", None,
         "discount, average per order line", "percent", "amber"),
        ("Profit at 30%+ discount", ui.money(f["discount"][f["discount"]["discount_pct"] >= 30]["total_profit"].sum()),
         None, "all order lines combined", "sell", "red"),
    ])
    with ui.card():
        ui.section("What the Risk agent says", ico="smart_toy")
        ui.md(text)
    c1, c2 = st.columns(2, gap="medium")
    with c1, ui.card():
        ui.chart(discount_chart(f["discount"]))
    with c2, ui.card():
        if not f["loss_sub"].empty:
            ui.chart(loss_chart(f["loss_sub"]))
    c3, c4 = st.columns(2, gap="medium")
    with c3, ui.card():
        ui.section("Sales drops vs same month last year")
        st.dataframe(f["drops"], width="stretch", hide_index=True, column_config={
            "sales": st.column_config.NumberColumn("Sales", format="dollar"),
            "last_year": st.column_config.NumberColumn("Last year", format="dollar"),
            "yoy_change_pct": st.column_config.NumberColumn("Change", format="%.1f%%")})
    with c4, ui.card():
        ui.section("Top loss-making products")
        st.dataframe(f["loss_prod"], width="stretch", hide_index=True, column_config={
            "profit": st.column_config.NumberColumn("Profit", format="dollar"),
            "avg_discount_pct": st.column_config.NumberColumn("Avg discount", format="%.1f%%")})


def page_report():
    ui.header("Report agent", "Executive report", "Collects results from the KPI, Forecast and Risk agents, writes a "
              "summary for management and fact-checks every number before building the PDF.", ico="description")
    with ui.card():
        c1, c2 = st.columns([3, 1], vertical_alignment="bottom")
        months = c1.slider("Forecast months in the report", 3, 6, 3)
        if c2.button("Generate report", type="primary", width="stretch"):
            with st.spinner("Collecting results and writing the summary..."):
                rep = run_agent("The Report agent", lambda: report_agent.generate(load_llm(), horizon=months))
            if rep:
                st.session_state.report = rep
    rep = st.session_state.get("report")
    if not rep:
        return
    with ui.card():
        if rep["unverified"]:
            st.markdown(ui.tag("Fact-check: numbers not found in data: " + ", ".join(rep["unverified"]), "warn"),
                        unsafe_allow_html=True)
        else:
            st.markdown(ui.tag(f"Fact-check passed  ·  {rep['attempts']} attempt(s)", "ok"), unsafe_allow_html=True)
        ui.md(rep["summary"].replace("\n", "  \n"))
        c1, c2 = st.columns([1, 3], vertical_alignment="center")
        c1.download_button("Download PDF", rep["pdf"], type="primary", icon=":material/download:",
                           file_name=rep["path"].name if rep["path"] else "executive_report.pdf", mime="application/pdf")
        if rep["path"]:
            c2.markdown(f'<div class="note">Saved to reports/{rep["path"].name}</div>', unsafe_allow_html=True)


def page_audit():
    ui.header("Governance", "Audit and safety", "How the copilot is kept safe, and a log of everything the agents did.",
              ico="verified_user")
    rules = [("database", "Read-only data", "SQL is checked by a guardrail (SELECT only) and the database is opened read-only."),
             ("visibility_off", "Privacy", "Customer names are never returned or sent to Power BI; only customer IDs are used."),
             ("how_to_reg", "Human in the loop", "The copilot shows its plan and waits for approval before running agents."),
             ("fact_check", "Fact-checking", "The report agent checks every number the LLM writes against the database."),
             ("menu_book", "Grounded answers", "Policy answers come only from company documents and show their source."),
             ("computer", "Local model", "With Ollama the data never leaves this computer."),
             ("history", "Audit trail", "Every plan, approval, rejection and agent run is logged to logs/audit.jsonl.")]
    ui.rules(rules)
    ui.section("Activity log", ico="history")
    rows = audit.read()
    if not rows:
        st.markdown('<div class="note">No actions logged yet. Use the AI Copilot first.</div>', unsafe_allow_html=True)
        return
    df = pd.DataFrame(rows)
    cols = ["time", "event"] + [c for c in ("question", "agent", "planner", "ok", "reason", "where", "error")
                                 if c in df.columns]
    st.dataframe(df[cols].astype(object).where(df[cols].notna(), "").astype(str), width="stretch", hide_index=True)


# ---------------- navigation + sidebar ----------------
nav = st.navigation({
    "Dashboard": [st.Page(page_overview, title="Overview", icon=":material/space_dashboard:", default=True)],
    "Agents": [st.Page(page_copilot, title="AI Copilot", icon=":material/account_tree:", url_path="copilot"),
               st.Page(page_analyst, title="Ask the Analyst", icon=":material/query_stats:", url_path="analyst"),
               st.Page(page_forecast, title="Forecast", icon=":material/trending_up:", url_path="forecast"),
               st.Page(page_risk, title="Risk alerts", icon=":material/warning:", url_path="risk"),
               st.Page(page_report, title="Executive report", icon=":material/description:", url_path="report")],
    "Governance": [st.Page(page_audit, title="Audit and safety", icon=":material/verified_user:", url_path="audit")],
})

with st.sidebar:
    try:
        provider, model = settings()
        llm_row, llm_dot = f"{provider} · {model}", "dot"
    except ValueError:
        llm_row, llm_dot = "not set, check .env", "dot off"
    st.logo(str(ROOT / "app" / "assets" / "logo.svg"), size="large")

    st.markdown(f'<div class="status"><div class="t">System status</div>'
                f'<div class="r"><span><span class="{llm_dot}"></span>LLM</span><b>{html.escape(llm_row)}</b></div>'
                f'<div class="r"><span><span class="dot"></span>Database</span><b>read-only</b></div>'
                f'<div class="r"><span><span class="dot"></span>Guardrails</span><b>on</b></div>'
                f'<div class="r"><span><span class="dot"></span>Audit log</span><b>recording</b></div></div>',
                unsafe_allow_html=True)

nav.run()
