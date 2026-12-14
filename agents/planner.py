"""Planner (supervisor) agent built with LangGraph.

Graph:   plan  ->  [human approval: interrupt]  ->  execute  ->  synthesize  -> END

- plan:       the LLM reads the question and makes a step-by-step plan: which agent to call with what input.
              If the LLM output is not valid JSON, a keyword rule-based planner is used (fallback).
- approval:   the graph PAUSES before "execute" (LangGraph interrupt + checkpointer). The user sees the
              plan in the app and clicks Approve or Reject  ->  Human-in-the-Loop (HITL).
- execute:    runs each step with the right specialist agent (Analyst, Forecast, Risk, Knowledge, Report).
- synthesize: if there was more than one step, the LLM combines all results into one answer.
"""
import json
import re
import uuid
from typing import Any, TypedDict

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph

from agents import forecast as fc_agent
from agents import knowledge as kn_agent
from agents import report as report_agent
from agents import risk as risk_agent
from agents.analyst import ask
from core import audit

AGENTS = ("analyst", "forecast", "risk", "knowledge", "report")
REGIONS = ("Central", "East", "South", "West")
CATEGORIES = ("Furniture", "Office Supplies", "Technology")
MAX_STEPS = 4

PLAN_PROMPT = """You are the planner of a retail BI copilot. Break the user's request into 1-{max_steps} steps.
Available agents:
- analyst:   answers a question from the sales database with SQL (totals, rankings, trends, comparisons).
             input = one clear data question.
- forecast:  predicts future monthly sales or profit. fields: metric ("sales"|"profit"),
             region (one of {regions} or null), category (one of {categories} or null), horizon (months, 3-12).
- risk:      scans for risks: sales drops, loss-making products, harmful discounts. no input.
- knowledge: answers company policy / KPI definition / target questions from company documents. input = question.
- report:    creates the executive PDF report. Use ONLY if the user asks for a report / summary PDF.

Use as few steps as possible. Reply with JSON only, like:
{{"steps": [{{"agent": "analyst", "input": "total sales by region in 2017"}},
            {{"agent": "forecast", "metric": "sales", "region": "West", "category": null, "horizon": 3}}]}}

User request: {question}"""

SYNTH_PROMPT = """You are a business analyst. Combine the results from several AI agents into ONE short answer
for a manager: at most 5 bullet points (one line each, no sub-bullets, no repetition), then one line starting
with "Recommendation:". Use only the numbers given, exactly as written (US dollars). Answer the request first.
Never recommend more discounts for loss-making products (high discounts cause the losses).
If the results give a safe discount cap, use exactly that cap.

User request: {question}

Agent results:
{results}"""


class State(TypedDict, total=False):
    question: str
    plan: list
    planner: str          # "llm" or "rules"
    results: list
    final: str


# ---------- plan ----------
def _clean_step(s: dict, question: str):
    a = str(s.get("agent", "")).lower().strip()
    if a not in AGENTS:
        return None
    step = {"agent": a}
    if a in ("analyst", "knowledge"):
        step["input"] = str(s.get("input") or question)
    if a == "forecast":
        step["metric"] = "profit" if str(s.get("metric", "")).lower() == "profit" else "sales"
        step["region"] = s.get("region") if s.get("region") in REGIONS else None
        step["category"] = s.get("category") if s.get("category") in CATEGORIES else None
        try:
            step["horizon"] = min(max(int(s.get("horizon") or 3), 3), 12)
        except (TypeError, ValueError):
            step["horizon"] = 3
    return step


def parse_plan(text: str, question: str):
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        return None
    try:
        data = json.loads(m.group(0))
    except json.JSONDecodeError:
        return None
    steps = [_clean_step(s, question) for s in data.get("steps", []) if isinstance(s, dict)]
    steps = [s for s in steps if s][:MAX_STEPS]
    return steps or None


def rule_plan(question: str) -> list:
    """Fallback planner: simple keywords, so the app still works if the LLM gives bad JSON."""
    q = question.lower()
    steps = []
    if any(w in q for w in ("policy", "rule", "target", "definition", "define", "what is", "meaning", "allowed")):
        steps.append({"agent": "knowledge", "input": question})
    if any(w in q for w in ("forecast", "predict", "next month", "next quarter", "future", "expect")):
        region = next((r for r in REGIONS if r.lower() in q), None)
        category = next((c for c in CATEGORIES if c.lower() in q), None)
        steps.append({"agent": "forecast", "metric": "profit" if "profit" in q else "sales",
                      "region": region, "category": category, "horizon": 3})
    if any(w in q for w in ("risk", "problem", "alert", "drop", "anomal", "loss-making", "warning")):
        steps.append({"agent": "risk"})
    if any(w in q for w in ("report", "pdf", "executive summary")):
        steps.append({"agent": "report"})
    if not steps:
        steps.append({"agent": "analyst", "input": question})
    return steps[:MAX_STEPS]


def make_plan(question: str, llm) -> tuple:
    reply = llm.invoke(PLAN_PROMPT.format(question=question, max_steps=MAX_STEPS, regions=", ".join(REGIONS),
                                          categories=", ".join(CATEGORIES))).content
    plan = parse_plan(reply, question)
    return (plan, "llm") if plan else (rule_plan(question), "rules")


def describe(step: dict) -> str:
    a = step["agent"]
    if a == "analyst":
        return f"Analyst agent: query the database for \"{step['input']}\""
    if a == "knowledge":
        return f"Knowledge agent (RAG): search company documents for \"{step['input']}\""
    if a == "forecast":
        scope = ", ".join(x for x in (step["region"], step["category"]) if x) or "all regions and categories"
        return f"Forecast agent: predict {step['metric']} for the next {step['horizon']} months ({scope})"
    if a == "risk":
        return "Risk agent: scan for sales drops, loss-making products and risky discounts"
    return "Report agent: build the executive PDF report (with fact-check)"


# ---------- execute ----------
def run_step(step: dict, llm, db_path=None) -> dict:
    a = step["agent"]
    out = {"step": step, "title": describe(step)}
    if a == "analyst":
        r = ask(step["input"], llm, db_path=db_path)
        out.update(kind="analyst", result=r,
                   text=r["answer"] or (f"Blocked: {r['blocked']}" if r.get("blocked") else f"Failed: {r['error']}"))
    elif a == "knowledge":
        r = kn_agent.answer(step["input"], llm)
        out.update(kind="knowledge", result=r, text=r["answer"])
    elif a == "forecast":
        r = fc_agent.forecast(step["metric"], step["horizon"], step["region"], step["category"], db_path=db_path)
        text = fc_agent.explain(r, llm)
        table = r["forecast"].to_string(index=False, float_format=lambda v: f"{v:,.2f}")
        out.update(kind="forecast", result=r, text=f"{text}\n\nForecast table:\n{table}\nMAPE: {r['mape']:.1f}%")
    elif a == "risk":
        f = risk_agent.scan(db_path=db_path)
        out.update(kind="risk", result=f, text=risk_agent.summarize(f, llm) + "\n" + risk_agent.limit_rule(f["discount"]))
    elif a == "report":
        r = report_agent.generate(llm, db_path=db_path)
        out.update(kind="report", result=r, text=r["summary"])
    return out


# ---------- graph ----------
def build_graph(llm, db_path=None, checkpointer=None, store=None):
    """store: dict where full agent outputs (DataFrames, PDF bytes) are kept per thread.
    The graph state itself only holds plain text, so the checkpointer can save it."""
    store = {} if store is None else store

    def plan_node(state: State):
        plan, how = make_plan(state["question"], llm)
        audit.log("plan", question=state["question"], planner=how, plan=plan)
        return {"plan": plan, "planner": how}

    def execute_node(state: State, config):
        results = []
        for step in state["plan"]:
            try:
                res = run_step(step, llm, db_path)
            except Exception as e:   # one failing agent must not crash the whole plan
                res = {"step": step, "title": describe(step), "kind": "error", "result": None, "text": f"Error: {e}"}
            audit.log("agent_run", agent=step["agent"], step=step, ok=res["kind"] != "error",
                      sql=(res.get("result") or {}).get("sql") if res["kind"] == "analyst" else None)
            results.append(res)
        store[config["configurable"]["thread_id"]] = results
        return {"results": [{"title": r["title"], "kind": r["kind"], "text": r["text"]} for r in results]}

    def synth_node(state: State):
        res = state["results"]
        if len(res) == 1:
            return {"final": res[0]["text"]}
        joined = "\n\n".join(f"[{r['title']}]\n{r['text']}" for r in res)
        return {"final": llm.invoke(SYNTH_PROMPT.format(question=state["question"], results=joined)).content}

    g = StateGraph(State)
    g.add_node("plan", plan_node)
    g.add_node("execute", execute_node)
    g.add_node("synthesize", synth_node)
    g.add_edge(START, "plan")
    g.add_edge("plan", "execute")
    g.add_edge("execute", "synthesize")
    g.add_edge("synthesize", END)
    # interrupt_before=execute  ->  the graph stops after planning and waits for a human
    return g.compile(checkpointer=checkpointer or InMemorySaver(), interrupt_before=["execute"])


class Copilot:
    """Small wrapper used by the Streamlit app: start() makes a plan and pauses, approve()/reject() continue."""

    def __init__(self, llm, db_path=None):
        self.store = {}
        self.graph = build_graph(llm, db_path, store=self.store)

    def start(self, question: str) -> dict:
        thread = {"configurable": {"thread_id": str(uuid.uuid4())}}
        state = self.graph.invoke({"question": question}, thread)
        return {"thread": thread, "question": question, "plan": state["plan"], "planner": state["planner"]}

    def approve(self, pending: dict, plan: list = None) -> dict:
        """plan: optional edited plan (the user may untick steps before approving)."""
        if plan is not None:
            self.graph.update_state(pending["thread"], {"plan": plan})
        audit.log("human_approved", question=pending["question"], plan=plan if plan is not None else pending["plan"])
        state = self.graph.invoke(None, pending["thread"])   # resume from the pause
        full = self.store.pop(pending["thread"]["configurable"]["thread_id"], state["results"])
        return {"question": pending["question"], "plan": state["plan"], "results": full, "final": state["final"]}

    def reject(self, pending: dict, reason: str = "") -> None:
        audit.log("human_rejected", question=pending["question"], plan=pending["plan"], reason=reason)
